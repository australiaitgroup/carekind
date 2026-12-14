"""W8 第 06 步：用标准库 sqlite3 实现 DraftStore、DraftUnitOfWork 和 AuditPort。

- create_database 只在文件不存在时建库；已有文件一律拒绝，不清空也不覆盖。SqliteDraftStore 只打开已建好的库。
- unit of work 先把四类写入暂存在内存；commit 时在一个 BEGIN IMMEDIATE 事务里依次插入
  Draft → 版本 → 防重复提交记录 → 成功审计，全部成功才 COMMIT，任何一步失败就 ROLLBACK。
  没有 commit 就离开 with，数据库根本没被写过。
- 同一幂等作用域只能提交一次，由 idempotency_records 的主键兜底：两个连接同时提交时，后提交的那个插入失败，
  整个事务回滚，抛 IdempotencyKeyTaken。不是靠"先查询再写入"。
- next_draft_id 在 draft_id_sequence 里插一行并立即提交，所以 ID 即使所在事务回滚也不会再分配。
- 拒绝 / 失败审计走 record()，用自己的短事务写入，和 Draft 事务分开；写入失败抛 DataAccessError。
- 每次操作开一个新连接，用完关闭；只用参数化 SQL。故障注入不在这里，在 tests/adapters/support.py。
"""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType

from carekind_w8.adapters.sqlite_schema import (
	AUDIT_COLUMNS,
	DRAFT_COLUMNS,
	IDEMPOTENCY_COLUMNS,
	SCHEMA_SQL,
	SCHEMA_VERSION,
	VERSION_COLUMNS,
	audit_from_row,
	audit_row,
	draft_from_row,
	draft_row,
	idempotency_from_row,
	idempotency_row,
	placeholders,
	version_from_row,
	version_row,
)
from carekind_w8.ports.records import (
	AuditEvent,
	DataAccessError,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyKeyTaken,
	IdempotencyRecord,
	IdempotencyScope,
)

# 另一个连接正在提交时，最多等这么久再报错
BUSY_TIMEOUT_SECONDS: float = 5.0
UNIQUE_VIOLATIONS: frozenset[str] = frozenset({"SQLITE_CONSTRAINT_PRIMARYKEY", "SQLITE_CONSTRAINT_UNIQUE"})


def connect(path: Path, *, read_only: bool = False) -> sqlite3.Connection:
	"""autocommit 模式（事务由代码显式 BEGIN / COMMIT），打开外键检查，按列名取值。"""
	uri = f"{path.resolve().as_uri()}?mode={'ro' if read_only else 'rw'}"
	connection = sqlite3.connect(uri, uri=True, timeout=BUSY_TIMEOUT_SECONDS, isolation_level=None)
	connection.row_factory = sqlite3.Row
	connection.execute("PRAGMA foreign_keys = ON")
	return connection


def rollback_if_open(connection: sqlite3.Connection) -> None:
	# COMMIT 本身失败时事务可能已经结束；只在仍有事务时回滚，避免新的错误盖住原来的错误
	if connection.in_transaction:
		connection.execute("ROLLBACK")


def create_database(path: Path) -> Path:
	"""新建并初始化一个空库，返回绝对路径。文件已存在就拒绝（FileExistsError），不会清空或覆盖。"""
	target = path.resolve()
	target.parent.mkdir(parents=True, exist_ok=True)
	# mode="x"：文件已存在时直接失败，避免"检查后再创建"之间被别人抢先
	with open(target, "x", encoding="utf-8"):
		pass
	try:
		with closing(connect(target)) as connection:
			connection.executescript(f"BEGIN; {SCHEMA_SQL} PRAGMA user_version = {SCHEMA_VERSION}; COMMIT;")
	except sqlite3.Error as error:
		# 只删除本函数刚刚新建的空文件，不碰别的文件
		target.unlink()
		raise DataAccessError("create_database", "建表失败") from error
	return target


def require_schema(path: Path) -> None:
	if not path.is_file():
		raise DataAccessError("open_database", "数据库文件不存在，请先初始化")
	try:
		with closing(connect(path, read_only=True)) as connection:
			version = connection.execute("PRAGMA user_version").fetchone()[0]
	except sqlite3.Error as error:
		raise DataAccessError("open_database", "无法打开数据库") from error
	if version != SCHEMA_VERSION:
		raise DataAccessError("open_database", f"表结构版本是 {version}，需要 {SCHEMA_VERSION}")


class SqliteDraftStore:
	"""同时实现 DraftStore（begin）和 AuditPort（record）：两种审计写进同一张 audit_events 表。"""

	def __init__(self, path: Path, *, draft_id_prefix: str = "DRAFT-DB-") -> None:
		self._path: Path = path.resolve()
		self._draft_id_prefix: str = draft_id_prefix
		require_schema(self._path)

	@property
	def path(self) -> Path:
		return self._path

	def begin(self) -> "SqliteDraftUnitOfWork":
		return SqliteDraftUnitOfWork(self)

	def record(self, event: AuditEvent) -> None:
		try:
			with closing(connect(self._path)) as connection:
				connection.execute("BEGIN IMMEDIATE")
				try:
					connection.execute(f"INSERT INTO audit_events ({AUDIT_COLUMNS}) VALUES ({placeholders(AUDIT_COLUMNS)})",
						audit_row(event))
					connection.execute("COMMIT")
				except sqlite3.Error:
					rollback_if_open(connection)
					raise
		except sqlite3.Error as error:
			raise DataAccessError("record_audit", "审计写入失败") from error

	# ---- 给 unit of work 用 ----

	def issue_draft_id(self) -> str:
		try:
			with closing(connect(self._path)) as connection:
				number = connection.execute("INSERT INTO draft_id_sequence DEFAULT VALUES").lastrowid
		except sqlite3.Error as error:
			raise DataAccessError("next_draft_id", "无法分配 Draft ID") from error
		return f"{self._draft_id_prefix}{number:04d}"

	def find_idempotency_record(self, scope: IdempotencyScope) -> IdempotencyRecord | None:
		sql = (f"SELECT {IDEMPOTENCY_COLUMNS} FROM idempotency_records "
			"WHERE organisation_id = ? AND principal_id = ? AND use_case = ? AND idempotency_key = ?")
		try:
			with closing(connect(self._path, read_only=True)) as connection:
				row = connection.execute(
					sql, (scope.organisation_id, scope.principal_id, scope.use_case, scope.idempotency_key),
				).fetchone()
		except sqlite3.Error as error:
			raise DataAccessError("find_idempotency_record", "查询防重复提交记录失败") from error
		return None if row is None else idempotency_from_row(row)

	def write_all(self, staged: "StagedWrites") -> None:
		"""在一个事务里写入全部暂存内容。失败时回滚，再按原因转换成 IdempotencyKeyTaken 或 DataAccessError。"""
		try:
			with closing(connect(self._path)) as connection:
				connection.execute("BEGIN IMMEDIATE")
				try:
					insert_staged(connection, staged)
					connection.execute("COMMIT")
				except sqlite3.Error:
					rollback_if_open(connection)
					raise
		except IdempotencyKeyTakenSignal as taken:
			raise IdempotencyKeyTaken(taken.scope) from None
		except sqlite3.Error as error:
			raise DataAccessError("commit", "数据库写入失败，本次全部撤销") from error


class IdempotencyKeyTakenSignal(sqlite3.Error):
	"""内部信号：幂等主键冲突。继承 sqlite3.Error，才能走同一条回滚路径。"""

	def __init__(self, scope: IdempotencyScope) -> None:
		super().__init__("idempotency key taken")
		self.scope: IdempotencyScope = scope


@dataclass
class StagedWrites:
	drafts: list[DraftRecord]
	versions: list[DraftVersionRecord]
	idempotency: list[IdempotencyRecord]
	audit: list[AuditEvent]


def insert_staged(connection: sqlite3.Connection, staged: StagedWrites) -> None:
	for draft in staged.drafts:
		connection.execute(f"INSERT INTO drafts ({DRAFT_COLUMNS}) VALUES ({placeholders(DRAFT_COLUMNS)})", draft_row(draft))
	for version in staged.versions:
		connection.execute(f"INSERT INTO draft_versions ({VERSION_COLUMNS}) VALUES ({placeholders(VERSION_COLUMNS)})",
			version_row(version))
	for record in staged.idempotency:
		try:
			connection.execute(
				f"INSERT INTO idempotency_records ({IDEMPOTENCY_COLUMNS}) VALUES ({placeholders(IDEMPOTENCY_COLUMNS)})",
				idempotency_row(record))
		except sqlite3.IntegrityError as error:
			# 只有主键冲突才是"作用域已被占用"；触发器、CHECK 等其他约束失败按存储故障处理
			if error.sqlite_errorname in UNIQUE_VIOLATIONS:
				raise IdempotencyKeyTakenSignal(record.scope) from error
			raise
	for event in staged.audit:
		connection.execute(f"INSERT INTO audit_events ({AUDIT_COLUMNS}) VALUES ({placeholders(AUDIT_COLUMNS)})",
			audit_row(event))


class SqliteDraftUnitOfWork:
	def __init__(self, store: SqliteDraftStore) -> None:
		self._store: SqliteDraftStore = store
		self._staged: StagedWrites = StagedWrites([], [], [], [])
		self._is_open: bool = True

	def __enter__(self) -> "SqliteDraftUnitOfWork":
		return self

	def __exit__(
		self,
		exc_type: type[BaseException] | None,
		exc_value: BaseException | None,
		traceback: TracebackType | None,
	) -> None:
		# 没提交就离开，或中途出错：丢弃暂存（数据库还没被写过）。异常照常向外抛出
		if self._is_open:
			self.rollback()

	def find_idempotency_record(self, scope: IdempotencyScope) -> IdempotencyRecord | None:
		self._require_open()
		return self._store.find_idempotency_record(scope)

	def next_draft_id(self) -> str:
		self._require_open()
		return self._store.issue_draft_id()

	def add_draft(self, draft: DraftRecord) -> None:
		self._require_open()
		self._staged.drafts.append(draft)

	def add_draft_version(self, version: DraftVersionRecord) -> None:
		self._require_open()
		self._staged.versions.append(version)

	def add_idempotency_record(self, record: IdempotencyRecord) -> None:
		self._require_open()
		self._staged.idempotency.append(record)

	def add_success_audit(self, event: AuditEvent) -> None:
		self._require_open()
		if event.outcome != "allowed":
			raise ValueError("unit of work 只记录成功审计；拒绝和失败走 AuditPort.record")
		self._staged.audit.append(event)

	def commit(self) -> None:
		self._require_open()
		try:
			self._check_every_draft_has_its_version()
			self._store.write_all(self._staged)
		finally:
			self._close()

	def rollback(self) -> None:
		self._close()

	def _check_every_draft_has_its_version(self) -> None:
		# 数据库的延迟外键也会拒绝；这里先检查，按接口约定抛 ValueError
		staged_versions = {(version.draft_id, version.draft_version) for version in self._staged.versions}
		for draft in self._staged.drafts:
			if (draft.draft_id, draft.current_version) not in staged_versions:
				raise ValueError(f"Draft {draft.draft_id} 缺少当前版本 {draft.current_version}，本次提交没有生效")

	def _require_open(self) -> None:
		if not self._is_open:
			raise RuntimeError("这个 unit of work 已经提交或回滚，不能再使用")

	def _close(self) -> None:
		self._staged = StagedWrites([], [], [], [])
		self._is_open = False


# ---- 只读读回：给测试和课堂演示看磁盘上的最终数据；不是 port 的一部分，service 用不到 ----

@dataclass(frozen=True)
class DatabaseContents:
	drafts: tuple[DraftRecord, ...]
	versions: tuple[DraftVersionRecord, ...]
	idempotency_records: tuple[IdempotencyRecord, ...]
	audit_events: tuple[AuditEvent, ...]


def read_database(path: Path) -> DatabaseContents:
	"""用只读连接（mode=ro）读出四类数据；读取本身不会修改数据库。"""
	require_schema(path)
	try:
		with closing(connect(path, read_only=True)) as connection:
			return DatabaseContents(
				tuple(draft_from_row(row) for row in connection.execute(f"SELECT {DRAFT_COLUMNS} FROM drafts ORDER BY rowid")),
				tuple(version_from_row(row) for row in connection.execute(
					f"SELECT {VERSION_COLUMNS} FROM draft_versions ORDER BY rowid")),
				tuple(idempotency_from_row(row) for row in connection.execute(
					f"SELECT {IDEMPOTENCY_COLUMNS} FROM idempotency_records ORDER BY rowid")),
				tuple(audit_from_row(row) for row in connection.execute(
					f"SELECT {AUDIT_COLUMNS} FROM audit_events ORDER BY audit_id")),
			)
	except sqlite3.Error as error:
		raise DataAccessError("read_database", "读取数据库失败") from error
