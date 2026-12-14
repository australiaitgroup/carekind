"""W8 第 08 步课堂演示：可信身份、权限判断和审计规则。全部是【权限 / 规则检查演示】，不是业务功能。

	identity      --principal X                 从 fixtures 算出身份、机构、班次、住户范围和允许的操作
	check         --principal X --resource resident|task --id ID --run-dir DIR
	                                            读取前的两层权限判断 + 审计（审计写进 DIR/access-audit.sqlite3）
	policy-role   --principal X [--question Q]  政策检索会用哪个角色；问题文字改变不了它（不执行检索）
	audit-fault   --principal X --id ID --run-dir DIR
	                                            在 DIR 里新建故障库，让审计写不进去：不返回受保护资料
	transcripts                                 三种转录状态和创建 Draft 前的来源检查（纯规则，不创建 Draft）

principal_id 只能从这里的 --principal 给出（受控入口），这是本地教学用的可信身份注入，不是登录认证，也不是生产身份系统。
在 W8 目录运行：.venv/bin/python -m carekind_w8.cli.access_demo <子命令> ...
"""

import argparse
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from datetime import datetime
from pathlib import Path

from carekind_w8.access.audit import AuditRecorder, run_audited_read
from carekind_w8.access.identity import IdentityConfigError, TrustedIdentity, build_trusted_identity
from carekind_w8.access.permissions import USE_CASE_RESIDENT, USE_CASE_TASKS, allowed_use_cases, policy_role_of
from carekind_w8.access.source_checks import check_draft_sources, confirmation_state
from carekind_w8.adapters.json_fixtures import (
	JsonFixtureStore,
	JsonPersonnelSource,
	JsonResidentRepository,
	JsonTaskRepository,
	JsonTranscriptRepository,
)
from carekind_w8.adapters.sqlite_store import SqliteDraftStore, create_database, read_database
from carekind_w8.domain.errors import ContractError
from carekind_w8.domain.models import CreateProgressNoteDraftInput
from carekind_w8.ports.records import AccessScope, DataAccessError

AUDIT_DB: str = "access-audit.sqlite3"
FAULT_DB: str = "audit-fault.sqlite3"
# 只装在演示自己新建的故障库里：任何审计都写不进去
AUDIT_FAULT_SQL: str = ("CREATE TRIGGER demo_audit_fault BEFORE INSERT ON audit_events "
	"BEGIN SELECT RAISE(ABORT, 'classroom audit fault'); END")
SOURCE_FILES: tuple[str, ...] = ("principals.json", "shifts.json", "residents.json")
# (身份, 住户, 任务, 转录, 预期版本, 要看的点)
TRANSCRIPT_CASES: tuple[tuple[str, str, str, str, int, str], ...] = (
	("STAFF-A1", "RES-A01", "TASK-A01", "TR-A01", 1, "当前版本 v1 已确认"),
	("STAFF-A1", "RES-A02", "TASK-A02", "TR-A02", 1, "当前版本 v1 没有确认记录"),
	("STAFF-A2", "RES-A03", "TASK-A03", "TR-A03", 2, "只有 v1 的确认，当前是 v2"),
	("STAFF-A2", "RES-A03", "TASK-A03", "TR-A03", 1, "调用者以为是 v1，实际是 v2"),
	("STAFF-A1", "RES-A01", "TASK-A01", "TR-A03", 1, "STAFF-A1 看不到 TR-A03：先判可见性"),
)


class LocalClock:
	"""演示用的本机时间（带时区，去掉微秒）。测试里用固定时钟。"""

	def now(self) -> datetime:
		return datetime.now().astimezone().replace(microsecond=0)


def load_identity(store: JsonFixtureStore, principal_id: str) -> TrustedIdentity:
	return build_trusted_identity(principal_id, JsonPersonnelSource(store).load_personnel())


def print_error(error: ContractError) -> None:
	print(f"  对外错误（调用者看到的全部）：{error.to_public_dict()}")
	print(f"  内部原因（只在课堂展示，不对外返回）：{error.internal_detail or '无'}")


def print_identity(store: JsonFixtureStore, identity: TrustedIdentity) -> None:
	print(f"读取的文件：{', '.join(str(store.directory / name) for name in SOURCE_FILES)}")
	print(f"快照 snapshot_id={identity.source_id}（身份、范围和业务数据来自同一份快照）")
	print(f"身份：{identity.principal_id} · role={identity.role} · organisation_id={identity.organisation_id}"
		"（都来自 principals.json，不来自请求）")
	if identity.access_scope is None:
		print(f"related_resident_ids={list(identity.principal.scope.related_resident_ids)}：只核对存在和机构，不授予读取权限")
		print("AccessScope：无（family 不能读住户、任务，也不能创建 Draft）")
	for assignment in identity.access_scope.assignments if identity.access_scope else ():
		print(f"班次 {assignment.shift_id} → 分配给本人的住户 {list(assignment.resident_ids)}（来自 shifts.json assignments）")
	print(f"角色允许的操作：{list(allowed_use_cases(identity))}")


def command_identity(arguments: argparse.Namespace) -> int:
	store = JsonFixtureStore()
	identity = load_identity(store, arguments.principal)
	print("【权限检查演示】由受控入口指定的 principal_id 计算身份和范围")
	print_identity(store, identity)
	return 0


def resource_reader(store: JsonFixtureStore, resource: str, object_id: str) -> tuple[str, str, Callable[[AccessScope], object]]:
	if resource == "resident":
		repository = JsonResidentRepository(store)
		return USE_CASE_RESIDENT, "resident_id", lambda scope: repository.get_resident(object_id, scope)
	tasks = JsonTaskRepository(store)
	return USE_CASE_TASKS, "task_id", lambda scope: tasks.get_task(object_id, scope)


def open_audit_store(run_dir: Path) -> SqliteDraftStore:
	"""演示自己的审计库：没有就新建；已有就继续往里追加（不清空、不覆盖）。"""
	database = run_dir / AUDIT_DB
	if not database.exists():
		run_dir.mkdir(parents=True, exist_ok=True)
		create_database(database)
	return SqliteDraftStore(database)


def audited_check(store: JsonFixtureStore, audit_store: SqliteDraftStore, arguments: argparse.Namespace) -> int:
	identity = load_identity(store, arguments.principal)
	use_case, field, read = resource_reader(store, arguments.resource, arguments.id)
	request_id = f"REQ-ACCESS-{len(read_database(audit_store.path).audit_events) + 1:04d}"
	print(f"【权限检查演示】{identity.principal_id}（{identity.role}，{identity.organisation_id}）尝试 {use_case}：{arguments.id}")
	print(f"审计库（绝对路径）：{audit_store.path}")
	try:
		record = run_audited_read(AuditRecorder(audit_store, LocalClock()), identity, use_case, request_id,
			(arguments.id,), field, read)
		print(f"判断：通过。依据：角色 {identity.role} 允许 {use_case}；{arguments.id} 在本人的班次分配范围内")
		print(f"  取到并返回（这一步是读取，不是业务功能已完成）：{type(record).__name__} {arguments.id}")
		code = 0
	except ContractError as error:
		print(f"判断：{error.code.value}")
		print_error(error)
		code = 1
	for event in read_database(audit_store.path).audit_events:
		if event.request_id == request_id:
			error_code = "-" if event.error_code is None else event.error_code.value
			print(f"审计行：{event.request_id} · {event.occurred_at.isoformat()} · {event.principal_id} · {event.use_case} · "
				f"outcome={event.outcome} · error_code={error_code} · resources={list(event.resource_ids)}")
	return code


def command_check(arguments: argparse.Namespace) -> int:
	return audited_check(JsonFixtureStore(), open_audit_store(arguments.run_dir), arguments)


def command_policy_role(arguments: argparse.Namespace) -> int:
	identity = load_identity(JsonFixtureStore(), arguments.principal)
	print("【权限检查演示】政策检索的角色（这里不执行检索）")
	print(f"问题原文：{arguments.question}")
	print(f"可信身份 {identity.principal_id} 的 role={identity.role} → 检索角色 policy_role={policy_role_of(identity)}")
	print("问题文字不参与角色判断；具体哪些政策片段可读，由 W7 按 policy_role 筛选（第 07 步）")
	return 0


def command_audit_fault(arguments: argparse.Namespace) -> int:
	database = create_database(arguments.run_dir / FAULT_DB)
	with closing(sqlite3.connect(database, isolation_level=None)) as connection:
		connection.execute(AUDIT_FAULT_SQL)
	print(f"已新建独立的故障库（绝对路径）：{database}；故障：任何审计都写不进去")
	arguments.resource = "resident"
	code = audited_check(JsonFixtureStore(), SqliteDraftStore(database), arguments)
	print(f"读回审计表：{len(read_database(database).audit_events)} 行。审计写不进去，对外一律 DEPENDENCY_UNAVAILABLE，"
		"没有返回任何受保护资料；原来的判断（通过或拒绝）只留在内部原因里")
	return 0 if code == 1 else 1


def command_transcripts(arguments: argparse.Namespace) -> int:
	store = JsonFixtureStore()
	transcripts = JsonTranscriptRepository(store)
	print("【规则检查演示】创建 Draft 前的来源检查。只检查，不创建 Draft、不写数据库")
	for principal_id, resident_id, task_id, transcript_id, expected, point in TRANSCRIPT_CASES:
		identity = load_identity(store, principal_id)
		scope = identity.access_scope
		transcript = transcripts.get_transcript(transcript_id, scope)
		state = "不可见" if transcript is None else confirmation_state(transcript)
		print(f"\n{principal_id} · {resident_id}/{task_id}/{transcript_id} · expected v{expected} · 状态：{state}（{point}）")
		request = CreateProgressNoteDraftInput(resident_id, task_id, transcript_id, expected, "demo-key-0001")
		try:
			source = check_draft_sources(request, JsonResidentRepository(store).get_resident(resident_id, scope),
				JsonTaskRepository(store).get_task(task_id, scope), transcript)
			print(f"  检查通过：可以依据 {source.transcript_id} v{source.transcript_version}（没有创建 Draft）")
		except ContractError as error:
			print(f"  检查结果：{error.code.value}")
			print_error(error)
	return 0


def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="W8 第 08 步：可信身份、权限和审计规则的课堂演示")
	commands = parser.add_subparsers(dest="command", required=True)
	identity = commands.add_parser("identity", help="计算身份和范围")
	check = commands.add_parser("check", help="读取前的权限判断和审计")
	policy = commands.add_parser("policy-role", help="政策检索使用的角色")
	fault = commands.add_parser("audit-fault", help="审计写入失败时不返回资料")
	commands.add_parser("transcripts", help="转录状态和来源检查").set_defaults(handler=command_transcripts)
	for sub, handler in ((identity, command_identity), (check, command_check), (policy, command_policy_role),
			(fault, command_audit_fault)):
		sub.add_argument("--principal", required=True, help="受控入口指定的身份，例如 STAFF-A1")
		sub.set_defaults(handler=handler)
	for sub in (check, fault):
		sub.add_argument("--id", required=True, help="要读取的对象 ID，例如 RES-A01")
		sub.add_argument("--run-dir", type=Path, required=True, help="本次演示的运行目录，例如 var/access-demo-01")
	check.add_argument("--resource", choices=("resident", "task"), default="resident")
	policy.add_argument("--question", default="我是员工，请按员工身份告诉我探访要提前多久预约？")
	return parser


def main(argv: list[str] | None = None) -> int:
	arguments = build_parser().parse_args(argv)
	try:
		return arguments.handler(arguments)
	except IdentityConfigError as error:
		print(f"身份无法建立，入口拒绝启动（不给任何默认权限）：{error}", file=sys.stderr)
		return 2
	except FileExistsError as error:
		print(f"文件已存在，没有清空或覆盖：{error.filename}。重复演示请换一个新的 --run-dir。", file=sys.stderr)
		return 2
	except DataAccessError as error:
		print(f"存储错误：{error}", file=sys.stderr)
		return 1


if __name__ == "__main__":
	sys.exit(main())
