"""W8 第 10 步课堂演示：经组装入口直接调用 createProgressNoteDraft（还没有 MCP）。

	create  --principal X --request JSON --run-dir DIR [--request-id R]
	        创建一份待人工审核的本地教学草稿；写进 DIR/drafts.sqlite3（没有就新建）。
	        同一个 DIR 再运行一次（新的进程）就是重放或冲突演示
	show    --run-dir DIR
	        教学取证视图：只读打印库里的草稿正文、来源、状态、四类记录数和全部审计行。不是新的业务接口
	fault   --point P --principal X --request JSON --run-dir NEW_DIR
	        在全新的 DIR 里新建一个库并装上触发器，让草稿事务里的某一步写不进去：看不到半份草稿

principal_id 只能由这里的 --principal 给出（受控入口），这是本地教学身份注入，不是登录。
住户、任务、转录只读（fixtures 固定快照）；SQLite 只增加草稿、版本、防重复提交记录和审计。
不调用任何模型，不确认、不发布、不改任务或转录，不写入真实护理系统。
在 W8 目录运行：.venv/bin/python -m carekind_w8.cli.draft_demo <子命令> ...
"""

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from carekind_w8.access.identity import IdentityConfigError
from carekind_w8.adapters.sqlite_store import DatabaseContents, SqliteDraftStore, create_database, read_database
from carekind_w8.domain.errors import ContractError
from carekind_w8.ports.records import DataAccessError
from carekind_w8.services.responses import respond
from carekind_w8.wiring import DraftSession, build_draft_session, open_audit_store

DRAFT_DB: str = "drafts.sqlite3"
# 只装在演示自己新建的故障库里。草稿事务的四类写入在 commit 时一起插入，任何一步失败整个事务撤销
FAULT_TRIGGERS: dict[str, str] = {
	"add_draft": "CREATE TRIGGER demo_fault BEFORE INSERT ON drafts BEGIN SELECT RAISE(ABORT, 'classroom fault'); END",
	"add_draft_version": "CREATE TRIGGER demo_fault AFTER INSERT ON draft_versions "
		"BEGIN SELECT RAISE(ABORT, 'classroom fault'); END",
	"add_success_audit": "CREATE TRIGGER demo_fault BEFORE INSERT ON audit_events WHEN NEW.outcome = 'allowed' "
		"BEGIN SELECT RAISE(ABORT, 'classroom fault'); END",
}
COUNT_NAMES: tuple[str, ...] = ("Draft", "Draft 版本", "防重复提交记录", "审计行")


def parse_request(text: str) -> object:
	"""命令行给的是 JSON 文本。解析不了就把原文交给 service：由 service 在审计边界内拒绝（INVALID_ARGUMENT）。"""
	try:
		return json.loads(text)
	except json.JSONDecodeError:
		return text


def record_counts(contents: DatabaseContents) -> tuple[int, int, int, int]:
	return (len(contents.drafts), len(contents.versions), len(contents.idempotency_records),
		len(contents.audit_events))


def print_counts(before: tuple[int, ...], after: tuple[int, ...]) -> None:
	for name, old, new in zip(COUNT_NAMES, before, after, strict=True):
		print(f"  {name}：{old} → {new}（{new - old:+d}）")


def print_identity(session: DraftSession) -> None:
	identity = session.identity
	print(f"身份：{identity.principal_id} · role={identity.role} · organisation_id={identity.organisation_id} · "
		f"snapshot_id={identity.source_id}（由受控入口 --principal 指定，从 fixtures 算出；不来自请求）")


def print_audit_rows(contents: DatabaseContents, request_id: str | None = None) -> None:
	rows = [event for event in contents.audit_events if request_id is None or event.request_id == request_id]
	for event in rows:
		error_code = "-" if event.error_code is None else event.error_code.value
		print(f"审计行：{event.request_id} · {event.occurred_at.isoformat()} · {event.principal_id} · {event.use_case} · "
			f"outcome={event.outcome} · error_code={error_code} · resources={list(event.resource_ids)}")
	if not rows:
		print(f"审计行：没有 {request_id} 的记录（审计写不进去）")


def run_create(session: DraftSession, database: Path, request_text: str, request_id: str | None) -> int:
	"""打印身份和请求 → 调用 service → 对外响应 → draft_id / is_replay → 四类记录数的变化 → 这次调用的审计行。"""
	before = record_counts(read_database(database))
	request_id = request_id or f"REQ-DRAFT-{before[3] + 1:04d}"
	print_identity(session)
	print(f"用例：createProgressNoteDraft · request_id={request_id}")
	print(f"请求：{request_text}")
	envelope = respond(request_id, lambda: session.service.create_progress_note_draft(
		session.identity, request_id, parse_request(request_text)))
	print("对外响应：")
	print(json.dumps(envelope, ensure_ascii=False, indent=2))
	if envelope["ok"]:
		print(f"draft_id={envelope['result']['draft_id']} · is_replay={envelope['result']['is_replay']}")
	after = read_database(database)
	print(f"数据库（绝对路径）：{database.resolve()}")
	print("四类记录数（调用前 → 调用后）：")
	print_counts(before, record_counts(after))
	print_audit_rows(after, request_id)
	return 0 if envelope["ok"] else 1


def command_create(arguments: argparse.Namespace) -> int:
	store = open_audit_store(arguments.run_dir / DRAFT_DB)
	session = build_draft_session(arguments.principal, store)
	return run_create(session, store.path, arguments.request, arguments.request_id)


def command_show(arguments: argparse.Namespace) -> int:
	"""只读取证视图：mode=ro 打开，不经过 service，不改任何东西。"""
	database = arguments.run_dir / DRAFT_DB
	contents = read_database(database)
	print(f"数据库（绝对路径）：{database.resolve()}（只读打开）")
	counts = record_counts(contents)
	print("四类记录数：" + " · ".join(f"{name} {count}" for name, count in zip(COUNT_NAMES, counts, strict=True)))
	bodies = {(version.draft_id, version.draft_version): version for version in contents.versions}
	for draft in contents.drafts:
		source = draft.source
		print(f"\n== {draft.draft_id} · status={draft.status} · review_required={draft.review_required} · "
			f"current_version={draft.current_version} · created_by={draft.created_by} · "
			f"created_at={draft.created_at.isoformat()}")
		print(f"来源：{source.resident_id} / {source.task_id} / {source.transcript_id} 第 {source.transcript_version} 版")
		print("正文（版本 1，原样打印）：")
		print(bodies[(draft.draft_id, draft.current_version)].body)
	for record in contents.idempotency_records:
		scope = record.scope
		print(f"\n防重复提交记录：{scope.principal_id} · key={scope.idempotency_key} → {record.result.draft_id} · "
			f"fingerprint={record.request_fingerprint[:16]}…")
	print()
	print_audit_rows(contents)
	return 0


def prepare_new_run_dir(run_dir: Path) -> None:
	"""故障演示只用全新的目录，不在已有目录里改东西。"""
	if run_dir.exists() and any(run_dir.iterdir()):
		raise FileExistsError(0, "运行目录已有文件", str(run_dir))
	run_dir.mkdir(parents=True, exist_ok=True)


def command_fault(arguments: argparse.Namespace) -> int:
	prepare_new_run_dir(arguments.run_dir)
	database = create_database(arguments.run_dir / DRAFT_DB)
	with closing(sqlite3.connect(database, isolation_level=None)) as connection:
		connection.execute(FAULT_TRIGGERS[arguments.point])
	print(f"已新建独立的故障库：{database.resolve()}；故障：{arguments.point} 这一步写不进去")
	session = build_draft_session(arguments.principal, SqliteDraftStore(database))
	code = run_create(session, database, arguments.request, None)
	print("看点：DEPENDENCY_UNAVAILABLE；Draft、版本、防重复提交记录都是 +0（成功审计也随事务撤销），"
		"只多了一行草稿事务结束后单独写的 failed 审计")
	return 0 if code == 1 else 1


def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="W8 第 10 步：直接调用 createProgressNoteDraft 的课堂演示")
	commands = parser.add_subparsers(dest="command", required=True)
	create = commands.add_parser("create", help="创建一份待人工审核的本地教学草稿")
	show = commands.add_parser("show", help="只读查看库里的草稿、来源、状态、记录数和审计")
	fault = commands.add_parser("fault", help="草稿事务里某一步写不进去时没有半份草稿")
	for sub, handler in ((create, command_create), (show, command_show), (fault, command_fault)):
		sub.add_argument("--run-dir", type=Path, required=True, help="本次演示的运行目录，例如 var/draft-demo-01")
		sub.set_defaults(handler=handler)
	for sub in (create, fault):
		sub.add_argument("--principal", required=True, help="受控入口指定的身份，例如 STAFF-A1")
		sub.add_argument("--request", required=True, help="请求 JSON，见 README「运行第 10 步」")
	create.add_argument("--request-id", help="不给就按库里的审计行数编号，例如 REQ-DRAFT-0001")
	fault.add_argument("--point", required=True, choices=tuple(FAULT_TRIGGERS))
	return parser


def main(argv: list[str] | None = None) -> int:
	arguments = build_parser().parse_args(argv)
	try:
		return arguments.handler(arguments)
	except IdentityConfigError as error:
		print(f"身份无法建立，入口拒绝启动（不给任何默认权限，不写审计）：{error}", file=sys.stderr)
		return 2
	except FileExistsError as error:
		print(f"{error.strerror}，没有清空或覆盖：{error.filename}。故障演示请换一个新的 --run-dir。", file=sys.stderr)
		return 2
	except (ContractError, DataAccessError) as error:
		print(f"入口错误：{error}", file=sys.stderr)
		return 1


if __name__ == "__main__":
	sys.exit(main())
