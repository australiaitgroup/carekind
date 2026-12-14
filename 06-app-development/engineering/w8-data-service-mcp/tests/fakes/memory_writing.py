"""第 05 步：Draft 写入边界和审计的内存 fake，只供测试和课堂演示。

原子性的做法：unit of work 先把写入暂存在自己的列表里；commit 时在一份状态副本上逐项写入，
全部成功才把副本换成正式状态。任何一步失败，副本直接丢弃，正式状态保持原样。
这能验证"全部提交或全部不生效"的可观察行为，但不能证明 SQLite 事务或真实并发安全（留到具体 adapter 步骤验证）。

fail_at 注入一次写入故障（DataAccessError），用来检查回滚：
- find_idempotency_record / add_draft / add_draft_version / add_idempotency_record / add_success_audit：对应操作失败
- commit_midway：commit 已在副本里写入 Draft 和版本之后中断
- record_audit：独立审计（AuditPort.record）写入失败
"""

from dataclasses import dataclass, field
from types import TracebackType
from typing import Literal

from carekind_w8.ports.records import (
	AuditEvent,
	DataAccessError,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyKeyTaken,
	IdempotencyRecord,
	IdempotencyScope,
)

FailurePoint = Literal[
	"find_idempotency_record", "add_draft", "add_draft_version", "add_idempotency_record",
	"add_success_audit", "commit_midway", "record_audit",
]
FAILURE_POINTS: tuple[str, ...] = (
	"find_idempotency_record", "add_draft", "add_draft_version", "add_idempotency_record",
	"add_success_audit", "commit_midway", "record_audit",
)
INJECTED_FAILURE: str = "注入的故障：写入中断"


@dataclass
class StoredState:
	"""已提交的数据。值都是不可变记录，所以复制容器就足以让副本和正式状态互不影响。"""

	drafts: dict[str, DraftRecord] = field(default_factory=dict)
	versions: dict[tuple[str, int], DraftVersionRecord] = field(default_factory=dict)
	idempotency: dict[IdempotencyScope, IdempotencyRecord] = field(default_factory=dict)
	audit: list[AuditEvent] = field(default_factory=list)

	def copy(self) -> "StoredState":
		return StoredState(dict(self.drafts), dict(self.versions), dict(self.idempotency), list(self.audit))


class InMemoryDraftStore:
	"""同时实现 DraftStore（begin）和 AuditPort（record）：真实系统里两种审计写进同一张审计表。"""

	def __init__(self, *, fail_at: FailurePoint | None = None, draft_id_prefix: str = "DRAFT-MEM-") -> None:
		if fail_at is not None and fail_at not in FAILURE_POINTS:
			raise ValueError(f"未知的故障点：{fail_at}")
		self.fail_at: FailurePoint | None = fail_at
		self._state: StoredState = StoredState()
		self._draft_id_prefix: str = draft_id_prefix
		self._issued_draft_ids: int = 0

	def begin(self) -> "InMemoryDraftUnitOfWork":
		return InMemoryDraftUnitOfWork(self)

	def record(self, event: AuditEvent) -> None:
		self.fail_if("record_audit")
		self._state.audit.append(event)

	# ---- 给 unit of work 用 ----

	def fail_if(self, point: FailurePoint) -> None:
		if self.fail_at == point:
			raise DataAccessError(point, INJECTED_FAILURE)

	def issue_draft_id(self) -> str:
		self._issued_draft_ids += 1
		return f"{self._draft_id_prefix}{self._issued_draft_ids:04d}"

	def committed(self) -> StoredState:
		return self._state

	def replace_state(self, new_state: StoredState) -> None:
		self._state = new_state

	# ---- 只给测试读回最终数据；不是 port 的一部分，service 用不到 ----

	def drafts(self) -> tuple[DraftRecord, ...]:
		return tuple(self._state.drafts.values())

	def draft_versions(self) -> tuple[DraftVersionRecord, ...]:
		return tuple(self._state.versions.values())

	def idempotency_records(self) -> tuple[IdempotencyRecord, ...]:
		return tuple(self._state.idempotency.values())

	def audit_events(self) -> tuple[AuditEvent, ...]:
		return tuple(self._state.audit)


class InMemoryDraftUnitOfWork:
	def __init__(self, store: InMemoryDraftStore) -> None:
		self._store: InMemoryDraftStore = store
		self._drafts: list[DraftRecord] = []
		self._versions: list[DraftVersionRecord] = []
		self._idempotency: list[IdempotencyRecord] = []
		self._audit: list[AuditEvent] = []
		self._is_open: bool = True

	def __enter__(self) -> "InMemoryDraftUnitOfWork":
		return self

	def __exit__(
		self,
		exc_type: type[BaseException] | None,
		exc_value: BaseException | None,
		traceback: TracebackType | None,
	) -> None:
		# 没提交就离开，或中途出错：丢弃暂存。异常照常向外抛出，不吞掉
		if self._is_open:
			self.rollback()

	def find_idempotency_record(self, scope: IdempotencyScope) -> IdempotencyRecord | None:
		self._require_open()
		self._store.fail_if("find_idempotency_record")
		return self._store.committed().idempotency.get(scope)

	def next_draft_id(self) -> str:
		self._require_open()
		return self._store.issue_draft_id()

	def add_draft(self, draft: DraftRecord) -> None:
		self._stage("add_draft", self._drafts, draft)

	def add_draft_version(self, version: DraftVersionRecord) -> None:
		self._stage("add_draft_version", self._versions, version)

	def add_idempotency_record(self, record: IdempotencyRecord) -> None:
		self._stage("add_idempotency_record", self._idempotency, record)

	def add_success_audit(self, event: AuditEvent) -> None:
		if event.outcome != "allowed":
			raise ValueError("unit of work 只记录成功审计；拒绝和失败走 AuditPort.record")
		self._stage("add_success_audit", self._audit, event)

	def commit(self) -> None:
		self._require_open()
		self._check_every_draft_has_its_version()
		working = self._store.committed().copy()
		for draft in self._drafts:
			working.drafts[draft.draft_id] = draft
		for version in self._versions:
			working.versions[(version.draft_id, version.draft_version)] = version
		self._store.fail_if("commit_midway")
		for record in self._idempotency:
			# 提交时再查一次：别的请求可能在本次 begin 之后先提交了同一个 key
			if record.scope in working.idempotency:
				self.rollback()
				raise IdempotencyKeyTaken(record.scope)
			working.idempotency[record.scope] = record
		working.audit.extend(self._audit)
		self._store.replace_state(working)
		self._close()

	def rollback(self) -> None:
		self._close()

	def _stage[Record](self, point: FailurePoint, staged: list[Record], record: Record) -> None:
		self._require_open()
		self._store.fail_if(point)
		staged.append(record)

	def _check_every_draft_has_its_version(self) -> None:
		staged_versions = {(version.draft_id, version.draft_version) for version in self._versions}
		for draft in self._drafts:
			if (draft.draft_id, draft.current_version) not in staged_versions:
				self.rollback()
				raise ValueError(f"Draft {draft.draft_id} 缺少当前版本 {draft.current_version}，本次提交没有生效")

	def _require_open(self) -> None:
		if not self._is_open:
			raise RuntimeError("这个 unit of work 已经提交或回滚，不能再使用")

	def _close(self) -> None:
		self._drafts.clear()
		self._versions.clear()
		self._idempotency.clear()
		self._audit.clear()
		self._is_open = False
