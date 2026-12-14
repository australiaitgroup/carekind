"""W8 第 06 步课堂演示：JSON 读取和 SQLite 写入。每个子命令单独运行，方便老师一步一步讲。

	query            从真实 fixtures 查询住户（STAFF-A1 查 RES-A01 / RES-A03 / RES-A99）
	init             在 --run-dir 里新建课堂数据库 classroom.sqlite3（已有文件就拒绝，不清空、不覆盖）
	save             往课堂数据库保存一组教学数据（Draft + 版本 + 防重复提交记录 + 成功审计），显示各增加几条
	show             用只读连接读回数据库内容（在另一个终端命令里运行，就是另一个进程）
	fail             在 --run-dir 里新建独立的故障演示库 fault-demo.sqlite3，让写入中途失败，读回证明没有残留
	record-failure   在故障演示库里单独记录一条 failed 审计，和被撤销的成功审计对比

写入演示只是存储操作示范：它直接用快照里 TR-A01 第 1 版的文字，不检查角色、确认状态或版本，
不是"根据已确认转录创建草稿"的业务功能（那是后续 service 的事）。数据全部是合成教学数据。
在 W8 目录运行：.venv/bin/python -m carekind_w8.cli.storage_demo <子命令> [--run-dir 目录]
"""

import argparse
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

from carekind_w8.adapters.json_fixtures import JsonFixtureStore, JsonResidentRepository, JsonTranscriptRepository
from carekind_w8.adapters.sqlite_store import SqliteDraftStore, create_database, read_database
from carekind_w8.domain.errors import ErrorCode
from carekind_w8.domain.models import DRAFT_STATUS, CreateProgressNoteDraftInput, ProgressNoteDraftCreated, ShiftAssignmentScope
from carekind_w8.domain.models import TranscriptSourceRef
from carekind_w8.ports.records import (
	USE_CASE_CREATE_DRAFT,
	AccessScope,
	AuditEvent,
	DataAccessError,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyKeyTaken,
	IdempotencyRecord,
	IdempotencyScope,
)

CLASSROOM_DB: str = "classroom.sqlite3"
FAULT_DB: str = "fault-demo.sqlite3"
# 演示用范围：代表"service 已经算好的范围"（按 fixtures 里 STAFF-A1 在 SHIFT-A-AM 的分配写出）。计算规则在第 08 步
SCOPE_STAFF_A1: AccessScope = AccessScope("ORG-A", "STAFF-A1", (ShiftAssignmentScope("SHIFT-A-AM", ("RES-A01", "RES-A02")),))
DEMO_REQUEST: CreateProgressNoteDraftInput = CreateProgressNoteDraftInput("RES-A01", "TASK-A01", "TR-A01", 1, "idem-demo-0001")
# 故障只装在演示自己新建的 fault-demo.sqlite3 里：插入防重复提交记录时失败（此时 Draft 和版本已在事务里）
FAULT_TRIGGER_SQL: str = (
	"CREATE TRIGGER demo_fault_midway BEFORE INSERT ON idempotency_records "
	"BEGIN SELECT RAISE(ABORT, 'classroom demo fault'); END"
)
TABLES: tuple[tuple[str, str], ...] = (
	("drafts", "草稿"), ("draft_versions", "草稿版本"), ("idempotency_records", "防重复提交记录"), ("audit_events", "审计事件"),
)


def demo_now() -> datetime:
	"""本机当前时间，带本机时区，去掉微秒，方便在课堂上读。"""
	return datetime.now().astimezone().replace(microsecond=0)


def count_rows(database: Path) -> dict[str, int]:
	contents = read_database(database)
	return dict(zip((name for name, _ in TABLES), (len(contents.drafts), len(contents.versions),
		len(contents.idempotency_records), len(contents.audit_events))))


def print_counts(before: dict[str, int] | None, after: dict[str, int]) -> None:
	for name, label in TABLES:
		change = "" if before is None else f"（{before[name]} → {after[name]}，增加 {after[name] - before[name]}）"
		print(f"  {label:<10} {name:<20} {after[name]} 条{change}")


def command_query(arguments: argparse.Namespace) -> int:
	store = JsonFixtureStore()
	snapshot = store.load()
	print(f"读取的 fixtures 目录：{store.directory}")
	print(f"快照：dataset_version={snapshot.dataset_version} · snapshot_id={snapshot.snapshot_id}（本进程只用这一份，不再重新读取）")
	residents = JsonResidentRepository(store)
	for resident_id in ("RES-A01", "RES-A03", "RES-A99"):
		record = residents.get_resident(resident_id, SCOPE_STAFF_A1)
		print(f"\nSTAFF-A1 查 {resident_id} → {type(record).__name__}")
		if record is not None:
			print(f"  {record}")
	print("\nRES-A03 存在但不在 STAFF-A1 的范围里，RES-A99 不存在：两者都是 None，调用方分不出来（第 05 步约定）。")
	return 0


def demo_writes(store: JsonFixtureStore, draft_id: str, now: datetime) -> tuple[DraftRecord, DraftVersionRecord, IdempotencyRecord, AuditEvent]:
	"""组装一次保存要写的四样东西。只是存储示范：不检查确认状态和版本（后续 service 的事）。"""
	transcript = JsonTranscriptRepository(store).get_transcript(DEMO_REQUEST.transcript_id, SCOPE_STAFF_A1)
	body = next(version.text for version in transcript.versions if version.version == DEMO_REQUEST.expected_transcript_version)
	source = TranscriptSourceRef(DEMO_REQUEST.transcript_id, DEMO_REQUEST.expected_transcript_version,
		DEMO_REQUEST.task_id, DEMO_REQUEST.resident_id)
	principal, organisation = SCOPE_STAFF_A1.principal_id, SCOPE_STAFF_A1.organisation_id
	result = ProgressNoteDraftCreated(draft_id, 1, DRAFT_STATUS, True, source, principal, now, False)
	scope = IdempotencyScope(organisation, principal, USE_CASE_CREATE_DRAFT, DEMO_REQUEST.idempotency_key)
	return (
		DraftRecord(draft_id, organisation, source, DRAFT_STATUS, True, 1, principal, now),
		DraftVersionRecord(draft_id, 1, body, principal, now),
		IdempotencyRecord(scope, DEMO_REQUEST.request_fingerprint(), result),
		AuditEvent("REQ-DEMO-0001", now, organisation, principal, USE_CASE_CREATE_DRAFT, "allowed", None,
			(draft_id, DEMO_REQUEST.transcript_id)),
	)


def save_demo_draft(database: Path) -> str:
	fixtures = JsonFixtureStore()
	snapshot = fixtures.load()
	with SqliteDraftStore(database).begin() as unit:
		draft_id = unit.next_draft_id()
		draft, version, idempotency, audit = demo_writes(fixtures, draft_id, demo_now())
		unit.add_draft(draft)
		unit.add_draft_version(version)
		unit.add_idempotency_record(idempotency)
		unit.add_success_audit(audit)
		unit.commit()
	print(f"写入的依据：fixtures 快照 {snapshot.snapshot_id} 里 TR-A01 的第 1 版（\"当前版本\"指这份快照里的版本）")
	return draft_id


def command_init(arguments: argparse.Namespace) -> int:
	database = create_database(arguments.run_dir / CLASSROOM_DB)
	print(f"已新建课堂数据库：{database}")
	print_counts(None, count_rows(database))
	return 0


def command_save(arguments: argparse.Namespace) -> int:
	database = (arguments.run_dir / CLASSROOM_DB).resolve()
	print(f"进程 {os.getpid()} 写入数据库：{database}")
	before = count_rows(database)
	try:
		draft_id = save_demo_draft(database)
	except IdempotencyKeyTaken:
		print(f"\n这个数据库已经用 {DEMO_REQUEST.idempotency_key} 保存过一次：数据库主键拒绝了第二次提交，本次什么都没写。")
		print("想再演示一遍，请换一个新的 --run-dir 重新 init。")
		print_counts(before, count_rows(database))
		return 1
	print(f"已提交：{draft_id}（status=draft，review_required=true，只是待审核草稿）")
	print_counts(before, count_rows(database))
	return 0


def command_show(arguments: argparse.Namespace) -> int:
	database = (arguments.run_dir / (FAULT_DB if arguments.fault_db else CLASSROOM_DB)).resolve()
	contents = read_database(database)
	print(f"进程 {os.getpid()} 用只读连接打开：{database}")
	print_counts(None, count_rows(database))
	for draft in contents.drafts:
		print(f"\n草稿 {draft.draft_id}：来源 {draft.source.transcript_id} 第 {draft.source.transcript_version} 版 · "
			f"status={draft.status} · created_at={draft.created_at.isoformat()}")
	for record in contents.idempotency_records:
		scope = record.scope
		print(f"防重复提交：{scope.organisation_id} / {scope.principal_id} / {scope.use_case} / {scope.idempotency_key} → {record.result.draft_id}")
	for event in contents.audit_events:
		code = "-" if event.error_code is None else event.error_code.value
		print(f"审计：{event.request_id} · outcome={event.outcome} · error_code={code} · resources={list(event.resource_ids)}")
	return 0


def command_fail(arguments: argparse.Namespace) -> int:
	database = create_database(arguments.run_dir / FAULT_DB)
	with closing(sqlite3.connect(database, isolation_level=None)) as connection:
		connection.execute(FAULT_TRIGGER_SQL)
	print(f"已新建独立的故障演示库：{database}")
	print("故障：插入防重复提交记录时失败。此时 Draft 和版本已经在同一个事务里插入了。")
	before = count_rows(database)
	try:
		save_demo_draft(database)
	except DataAccessError as error:
		print(f"写入失败：{error}")
	print("读回（四类成功数据都应是 0）：")
	print_counts(before, count_rows(database))
	return 0


def command_record_failure(arguments: argparse.Namespace) -> int:
	database = (arguments.run_dir / FAULT_DB).resolve()
	store = SqliteDraftStore(database)
	store.record(AuditEvent("REQ-DEMO-0001", demo_now(), "ORG-A", "STAFF-A1", USE_CASE_CREATE_DRAFT,
		"failed", ErrorCode.DEPENDENCY_UNAVAILABLE, (DEMO_REQUEST.transcript_id,)))
	print(f"已在 {database} 单独记录一条 failed 审计（独立的短事务，不在被撤销的 Draft 事务里）。")
	for event in read_database(database).audit_events:
		print(f"  审计：{event.request_id} · outcome={event.outcome} · error_code={event.error_code.value}")
	print("被撤销的那条 outcome=allowed 成功审计不在表里：它和 Draft 一起回滚了。留下的只有这条失败记录。")
	return 0


def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="W8 第 06 步：JSON 读取和 SQLite 写入的课堂演示")
	commands = parser.add_subparsers(dest="command", required=True)
	commands.add_parser("query", help="从真实 fixtures 查询住户").set_defaults(handler=command_query)
	for name, handler, help_text in (
		("init", command_init, "新建课堂数据库"), ("save", command_save, "保存一组教学数据"),
		("show", command_show, "只读读回"), ("fail", command_fail, "在独立故障库里演示中途失败"),
		("record-failure", command_record_failure, "单独记录失败审计"),
	):
		sub = commands.add_parser(name, help=help_text)
		sub.add_argument("--run-dir", type=Path, required=True, help="本次演示的运行目录，例如 var/storage-demo-01")
		sub.set_defaults(handler=handler)
		if name == "show":
			sub.add_argument("--fault-db", action="store_true", help="读故障演示库 fault-demo.sqlite3")
	return parser


def main(argv: list[str] | None = None) -> int:
	arguments = build_parser().parse_args(argv)
	try:
		return arguments.handler(arguments)
	except FileExistsError as error:
		print(f"文件已存在，没有清空或覆盖：{error.filename}。重复演示请换一个新的 --run-dir。", file=sys.stderr)
		return 2
	except DataAccessError as error:
		print(f"存储错误：{error}", file=sys.stderr)
		return 1


if __name__ == "__main__":
	sys.exit(main())
