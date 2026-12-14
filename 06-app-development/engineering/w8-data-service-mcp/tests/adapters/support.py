"""第 06 步测试设施：准备临时 fixtures 目录、临时 SQLite 库，以及在临时库里注入故障。

故障注入只在这里（测试设施），不在 src/ 的真实实现里：
- 用 SQLite 触发器让某一张表的 INSERT 失败（RAISE(ABORT)），失败发生在真实的写入事务里；
- 用改表名让查询失败（模拟"查不了防重复提交记录"）。
这些都只作用于测试自己创建的临时库，不碰课堂数据库或 fixtures/。
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from carekind_w8.adapters.sqlite_store import create_database, read_database, SqliteDraftStore
from carekind_w8.domain.models import to_json_data
from carekind_w8.ports.records import (
	PrincipalRecord,
	ResidentRecord,
	ShiftAssignmentRecord,
	ShiftRecord,
	TaskRecord,
	TranscriptRecord,
)
from tests.contracts.write_contracts import StoredWrites, WriteSide

REAL_FIXTURES: Path = Path(__file__).resolve().parents[2] / "fixtures"

# 契约测试的故障点 → 在真实 SQLite 里制造同类失败的 SQL。
# 真实实现先在内存暂存、commit 时才插入，所以 add_* 的故障在 commit 时出现（契约只要求"出错且什么都没留下"）。
FAULT_SQL: dict[str, str] = {
	"add_draft": "CREATE TRIGGER fault BEFORE INSERT ON drafts BEGIN SELECT RAISE(ABORT, 'injected'); END",
	"add_draft_version": "CREATE TRIGGER fault BEFORE INSERT ON draft_versions BEGIN SELECT RAISE(ABORT, 'injected'); END",
	# Draft 和版本都已经插入事务之后才中断
	"commit_midway": "CREATE TRIGGER fault AFTER INSERT ON draft_versions BEGIN SELECT RAISE(ABORT, 'injected'); END",
	"add_idempotency_record":
		"CREATE TRIGGER fault BEFORE INSERT ON idempotency_records BEGIN SELECT RAISE(ABORT, 'injected'); END",
	# 成功审计和独立审计写进同一张表，按 outcome 区分
	"add_success_audit": "CREATE TRIGGER fault BEFORE INSERT ON audit_events WHEN NEW.outcome = 'allowed' "
		"BEGIN SELECT RAISE(ABORT, 'injected'); END",
	"record_audit": "CREATE TRIGGER fault BEFORE INSERT ON audit_events WHEN NEW.outcome <> 'allowed' "
		"BEGIN SELECT RAISE(ABORT, 'injected'); END",
	"find_idempotency_record": "ALTER TABLE idempotency_records RENAME TO idempotency_records_hidden",
}


def write_json(path: Path, data: object) -> None:
	path.write_text(json.dumps(data, ensure_ascii=False, indent="\t"), encoding="utf-8")


def principal_json(record: PrincipalRecord) -> dict[str, object]:
	"""与 principals.json 相同：每种角色只写自己的范围字段。"""
	data = to_json_data(record)
	data.pop("related_resident_ids" if record.role == "staff" else "assigned_shift_ids")
	return data


def shift_json(shift: ShiftRecord, assignments: tuple[ShiftAssignmentRecord, ...]) -> dict[str, object]:
	data = to_json_data(shift)
	data["assignments"] = [
		{"staff_id": item.staff_id, "resident_ids": list(item.resident_ids)} for item in assignments if item.shift_id == shift.shift_id
	]
	return data


def write_fixture_directory(
	directory: Path,
	*,
	residents: tuple[ResidentRecord, ...] | list[ResidentRecord] = (),
	shifts: tuple[ShiftRecord, ...] | list[ShiftRecord] = (),
	tasks: tuple[TaskRecord, ...] | list[TaskRecord] = (),
	transcripts: tuple[TranscriptRecord, ...] | list[TranscriptRecord] = (),
	principals: tuple[PrincipalRecord, ...] | list[PrincipalRecord] = (),
	assignments: tuple[ShiftAssignmentRecord, ...] = (),
) -> Path:
	"""把记录写成和第 03 步 fixtures 同样字段名的 JSON 文件。第 08 步起快照还读 principals.json 和班次的 assignments。"""
	directory.mkdir(parents=True, exist_ok=True)
	write_json(directory / "manifest.json", {"dataset_id": "w8-test", "dataset_version": "test", "synthetic": True})
	for name, records in (("residents.json", residents), ("tasks.json", tasks), ("transcripts.json", transcripts)):
		write_json(directory / name, to_json_data(list(records)))
	write_json(directory / "shifts.json", [shift_json(shift, assignments) for shift in shifts])
	write_json(directory / "principals.json", [principal_json(record) for record in principals])
	return directory


def copy_real_fixtures(directory: Path) -> Path:
	"""把正式 fixtures 复制到临时目录，供负例修改；不写回 fixtures/。"""
	directory.mkdir(parents=True, exist_ok=True)
	for source in REAL_FIXTURES.glob("*.json"):
		(directory / source.name).write_bytes(source.read_bytes())
	return directory


def install_fault(database: Path, point: str) -> None:
	with closing(sqlite3.connect(database, isolation_level=None)) as connection:
		connection.execute(FAULT_SQL[point])


def count_rows(database: Path) -> dict[str, int]:
	"""直接数四张业务表的行数（不经过 adapter），用来确认没有残留。"""
	with closing(sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True)) as connection:
		return {
			table: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
			for table in ("drafts", "draft_versions", "idempotency_records", "audit_events")
		}


def sqlite_write_side(directory: Path, fail_at: str | None = None) -> WriteSide:
	database = create_database(directory / "test.sqlite3")
	if fail_at is not None:
		install_fault(database, fail_at)
	store = SqliteDraftStore(database)

	def read_back() -> StoredWrites:
		contents = read_database(database)
		return StoredWrites(contents.drafts, contents.versions, contents.idempotency_records, contents.audit_events)

	return WriteSide(drafts=store, audit=store, read_back=read_back)
