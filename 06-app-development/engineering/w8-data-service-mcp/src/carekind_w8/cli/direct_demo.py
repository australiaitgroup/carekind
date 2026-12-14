"""W8 第 09 步课堂演示：经组装入口直接调用三个只读 service（还没有 MCP）。

	call              --principal X --use-case U --request JSON --run-dir DIR
	                  调用一个 service；审计追加到 DIR/direct-audit.sqlite3（没有就新建）
	dependency-fault  --principal X --run-dir DIR
	                  在新的 DIR 里复制一份 W7 索引并改坏一个向量，再用它组装 searchPolicy：依赖故障
	audit-fault       --principal X --request JSON --run-dir DIR
	                  在新的 DIR 里新建一个写不进审计的库，再调用 getResidentContext：不返回业务资料

U 是 getResidentContext / getShiftTasks / searchPolicy。principal_id 只能由这里的 --principal 给出（受控入口），
这是本地教学身份注入，不是登录。故障只放在演示自己新建的目录里（改坏的索引副本、带触发器的新库），service 里没有测试后门。
住户和任务数据只读；SQLite 只增加审计行。searchPolicy 会离线加载本机缓存的向量模型（第 07 步），不调用生成式模型。
在 W8 目录运行：.venv/bin/python -m carekind_w8.cli.direct_demo <子命令> ...
"""

import argparse
import json
import shutil
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from carekind_w8.access.identity import IdentityConfigError
from carekind_w8.access.permissions import USE_CASE_POLICY, USE_CASE_RESIDENT, USE_CASE_TASKS
from carekind_w8.adapters.sqlite_store import SqliteDraftStore, create_database, read_database
from carekind_w8.adapters.w7_loader import W7_DIR, load_w7_modules
from carekind_w8.adapters.w7_policy import W7PolicySearch, require_offline_mode
from carekind_w8.domain.errors import ContractError
from carekind_w8.ports.records import DataAccessError
from carekind_w8.services.responses import respond
from carekind_w8.wiring import ReadSession, build_read_session, open_audit_store

AUDIT_DB: str = "direct-audit.sqlite3"
FAULT_DB: str = "audit-fault.sqlite3"
BROKEN_INDEX: str = "broken-index"
# 只装在演示自己新建的故障库里：任何审计都写不进去
AUDIT_FAULT_SQL: str = ("CREATE TRIGGER demo_audit_fault BEFORE INSERT ON audit_events "
	"BEGIN SELECT RAISE(ABORT, 'classroom audit fault'); END")
FAULT_QUESTION_REQUEST: str = json.dumps({"question": "家属探访需要提前多久预约？", "as_of": "2026-12-14", "top_k": 3},
	ensure_ascii=False)
USE_CASES: tuple[str, ...] = (USE_CASE_RESIDENT, USE_CASE_TASKS, USE_CASE_POLICY)


def parse_request(text: str) -> object:
	"""命令行给的是 JSON 文本。解析不了就把原文交给 service：由 service 在审计边界内拒绝（INVALID_ARGUMENT）。"""
	try:
		return json.loads(text)
	except json.JSONDecodeError:
		return text


def service_call(session: ReadSession, use_case: str, request_id: str, request: object) -> Callable[[], object]:
	services, identity = session.services, session.identity
	if use_case == USE_CASE_RESIDENT:
		return lambda: services.residents.get_resident_context(identity, request_id, request)
	if use_case == USE_CASE_TASKS:
		return lambda: services.tasks.get_shift_tasks(identity, request_id, request)
	return lambda: services.policy.search_policy(identity, request_id, request)


def print_identity(session: ReadSession) -> None:
	identity = session.identity
	print(f"身份：{identity.principal_id} · role={identity.role} · organisation_id={identity.organisation_id} · "
		f"snapshot_id={identity.source_id}（由受控入口 --principal 指定，从 fixtures 算出；不来自请求）")


def print_audit(database: Path, request_id: str) -> None:
	print(f"审计库（绝对路径）：{database.resolve()}")
	rows = [event for event in read_database(database).audit_events if event.request_id == request_id]
	for event in rows:
		error_code = "-" if event.error_code is None else event.error_code.value
		print(f"审计行：{event.request_id} · {event.occurred_at.isoformat()} · {event.principal_id} · {event.use_case} · "
			f"outcome={event.outcome} · error_code={error_code} · resources={list(event.resource_ids)}")
	if not rows:
		print(f"审计行：没有 {request_id} 的记录（审计写不进去）")


def run_call(session: ReadSession, database: Path, use_case: str, request_text: str) -> int:
	"""打印身份和请求 → 调用 service → 打印对外响应 → 读回这次调用的审计行。"""
	request_id = f"REQ-DIRECT-{len(read_database(database).audit_events) + 1:04d}"
	print_identity(session)
	print(f"用例：{use_case} · request_id={request_id}")
	print(f"请求：{request_text}")
	envelope = respond(request_id, service_call(session, use_case, request_id, parse_request(request_text)))
	print("对外响应：")
	print(json.dumps(envelope, ensure_ascii=False, indent=2))
	print_audit(database, request_id)
	return 0 if envelope["ok"] else 1


def prepare_new_run_dir(run_dir: Path) -> None:
	"""故障演示只用全新的目录，不在已有目录里改东西；运行证据不能写进 W7。"""
	if run_dir.resolve().is_relative_to(W7_DIR.resolve()):
		raise FileExistsError(0, "运行目录不能在 W7 里", str(run_dir))
	if run_dir.exists() and any(run_dir.iterdir()):
		raise FileExistsError(0, "运行目录已有文件", str(run_dir))
	run_dir.mkdir(parents=True, exist_ok=True)


def command_call(arguments: argparse.Namespace) -> int:
	if arguments.use_case == USE_CASE_POLICY:
		require_offline_mode()
	store = open_audit_store(arguments.run_dir / AUDIT_DB)
	session = build_read_session(arguments.principal, store)
	return run_call(session, store.path, arguments.use_case, arguments.request)


def command_dependency_fault(arguments: argparse.Namespace) -> int:
	prepare_new_run_dir(arguments.run_dir)
	broken = arguments.run_dir / BROKEN_INDEX
	shutil.copytree(load_w7_modules().default_index_dir, broken, ignore=shutil.ignore_patterns("*.md"))
	vectors = broken / "vectors.jsonl"
	vectors.write_text(vectors.read_text(encoding="utf-8").replace("0.0", "0.1", 1), encoding="utf-8")
	print(f"已复制 W7 索引到 {broken.resolve()}，并改动副本 vectors.jsonl 里的一个数字（W7 原索引没有改动）")
	require_offline_mode()
	store = open_audit_store(arguments.run_dir / AUDIT_DB)
	session = build_read_session(arguments.principal, store, policy_search=W7PolicySearch(index_dir=broken))
	code = run_call(session, store.path, USE_CASE_POLICY, FAULT_QUESTION_REQUEST)
	print("看点：索引坏了是依赖故障（DEPENDENCY_UNAVAILABLE，审计 failed），不是\"没有匹配\"的空结果")
	return 0 if code == 1 else 1


def command_audit_fault(arguments: argparse.Namespace) -> int:
	prepare_new_run_dir(arguments.run_dir)
	database = create_database(arguments.run_dir / FAULT_DB)
	with closing(sqlite3.connect(database, isolation_level=None)) as connection:
		connection.execute(AUDIT_FAULT_SQL)
	print(f"已新建独立的故障库：{database.resolve()}；故障：任何审计都写不进去")
	session = build_read_session(arguments.principal, SqliteDraftStore(database))
	code = run_call(session, database, USE_CASE_RESIDENT, arguments.request)
	print("看点：读取本身成功了，但审计写不进去，所以对外只有 DEPENDENCY_UNAVAILABLE，响应里没有住户资料")
	return 0 if code == 1 else 1


def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="W8 第 09 步：直接调用三个只读 service 的课堂演示")
	commands = parser.add_subparsers(dest="command", required=True)
	call = commands.add_parser("call", help="调用一个 service")
	dependency = commands.add_parser("dependency-fault", help="政策索引损坏时的依赖故障")
	audit = commands.add_parser("audit-fault", help="审计写不进去时不返回资料")
	for sub, handler in ((call, command_call), (dependency, command_dependency_fault), (audit, command_audit_fault)):
		sub.add_argument("--principal", required=True, help="受控入口指定的身份，例如 STAFF-A1")
		sub.add_argument("--run-dir", type=Path, required=True, help="本次演示的运行目录，例如 var/direct-demo-01")
		sub.set_defaults(handler=handler)
	call.add_argument("--use-case", required=True, choices=USE_CASES)
	for sub in (call, audit):
		sub.add_argument("--request", required=True, help="请求 JSON，例如 '{\"resident_id\": \"RES-A01\"}'")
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
