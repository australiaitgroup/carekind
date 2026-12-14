"""生成 docs/8 permission-matrix.html。

数据只来自：var/page8-capture/ 里 capture8.sh 保存的实际运行输出和 unittest -v 输出、fixtures 的 JSON 原文、
access/ 的源码，以及用 build_trusted_identity 实际算出的范围。命令必须和 W8 README 一致，
测试数量必须和 -v 输出一致，演示说法必须能在输出里找到，否则停止。
在 W8 目录运行：.venv/bin/python -B docs/page-build/build8.py
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

HERE: Path = Path(__file__).resolve().parent
W8: Path = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(W8 / "src"))
sys.path.insert(0, str(W8))
from spec8 import DEMO, STEP8  # noqa: E402

from carekind_w8.access.identity import build_trusted_identity  # noqa: E402
from carekind_w8.adapters.json_fixtures import JsonFixtureStore, JsonPersonnelSource  # noqa: E402
from tests.contracts.seed import STAFF_SCOPES  # noqa: E402

CAPTURE: Path = W8 / "var" / "page8-capture"
TEMPLATE: str = (HERE / "page8.template.html").read_text(encoding="utf-8")
PAGE6: str = (W8 / "docs" / "6 storage-adapters.html").read_text(encoding="utf-8")
README: str = (W8 / "README.md").read_text(encoding="utf-8")
TIME: str = (CAPTURE / "time.txt").read_text(encoding="utf-8").strip()
CD: str = "cd 06-app-development/engineering/w8-data-service-mcp"
ACCESS_TESTS: str = ".venv/bin/python -m unittest discover -s tests/access -t . -v"
ALL_TESTS: str = ".venv/bin/python -m unittest discover -s tests -v"


def out(name: str) -> str:
	text = (CAPTURE / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")
	assert "/Users/" not in text, name
	return text


def public_line(name: str) -> str:
	return next(line for line in out(name).splitlines() if "对外错误" in line).strip()


def source_lines(path: Path, start: str, stop: str) -> str:
	text = path.read_text(encoding="utf-8")
	assert text.count(start) == 1, start
	begin = text.index(start)
	return text[begin:text.index(stop, begin + len(start))].rstrip("\n")


# ---- 测试数量：以 -v 输出为准 ----
UNITTEST: str = out("unittest")
ACCESS_V: str = out("unittest-access")
per_file = Counter(re.findall(r"\(tests\.access\.(test_\w+)\.", ACCESS_V))
total_access = int(re.search(r"Ran (\d+) tests", ACCESS_V).group(1))
total_all = int(re.search(r"Ran (\d+) tests", UNITTEST).group(1))
assert ACCESS_V.rstrip().endswith("OK\n[退出码 0]") or "\nOK\n" in ACCESS_V, "本步测试没有全部通过"
assert "OK (skipped=3)" in UNITTEST and sum(per_file.values()) == total_access
TEST_WHAT: dict[str, str] = {
	"test_identity": "A1 = A01+A02、A2 = A03、B1 只有机构 B；同机构不等于分配；与第 05 步手写范围相等；family 没有范围；坏数据明确失败；真实 JSON 与内存种子一致",
	"test_permissions": "矩阵；family 读住户 / 任务 / 创建都 ACCESS_DENIED，RES-A01 与 RES-A99 对外相同；请求带身份字段 → INVALID_ARGUMENT；问题文字改不了政策角色；不可见与不存在对外相同；别人的任务取不到；跨机构",
	"test_source_checks": "三种状态；已确认通过、未确认、v1 ≠ v2、版本冲突 details、先可见性后版本、跨住户 / 跨任务 / 跨机构、公开错误不含转录正文",
	"test_audit": "allowed 字段；denied、failed；审计失败不返回资料；拒绝 + 审计失败的公开 / 内部错误；权限通过后业务失败不留成功审计；写入故障只留 failed；不含住户资料；真实 SQLite 5 项",
	"test_access_boundaries": "access 只导入 domain、ports；独立进程里不加载 sqlite3、mcp、W7、adapters、cli",
}
assert set(per_file) == set(TEST_WHAT), per_file
TESTS = [[f"tests/access/{name}.py", TEST_WHAT[name], per_file[name]] for name in TEST_WHAT]

# ---- 范围：读 fixtures 原文，用正式代码实际算 ----
PRINCIPALS: list[dict] = json.loads((W8 / "fixtures" / "principals.json").read_text(encoding="utf-8"))
SHIFTS: list[dict] = json.loads((W8 / "fixtures" / "shifts.json").read_text(encoding="utf-8"))
RESIDENT_ORG: dict[str, str] = {item["resident_id"]: item["organisation_id"]
	for item in json.loads((W8 / "fixtures" / "residents.json").read_text(encoding="utf-8"))}
FACTS = JsonPersonnelSource(JsonFixtureStore()).load_personnel()
assert FACTS.source_id in out("identity-a1")


def scope_view(record: dict) -> dict:
	identity = build_trusted_identity(record["principal_id"], FACTS)
	dump = lambda value: json.dumps(value, ensure_ascii=False, indent=1)  # noqa: E731
	pid, org = record["principal_id"], record["organisation_id"]
	if record["role"] == "family":
		related = record["related_resident_ids"]
		steps = [[f"role = family，organisation_id = {org}", "principals.json"],
			[f"related_resident_ids = {related}：只核对住户存在、属于 {org}", "residents.json"],
			["family 没有 assigned_shift_ids，不读班次分配", "权限矩阵：family 只能 searchPolicy"]]
		assert identity.access_scope is None
		return {"principal": dump(record), "shift": "（family 不读班次分配）", "steps": steps, "has_scope": False,
			"result": f"结果：{pid} 没有 AccessScope。related_resident_ids 只核对数据关联，本课不授予读取住户的权限。"}
	shift = next(item for item in SHIFTS if item["shift_id"] in record["assigned_shift_ids"])
	mine = next(item for item in shift["assignments"] if item["staff_id"] == pid)
	others = [item for item in shift["assignments"] if item["staff_id"] != pid]
	steps = [[f"role = staff，organisation_id = {org}，assigned_shift_ids = {record['assigned_shift_ids']}", "principals.json"],
		[f"班次 {shift['shift_id']} 存在，属于 {shift['organisation_id']}（和本人机构相同）", "shifts.json"],
		[f"这个班次的 assignments 里有且只有一条给 {pid}：{mine['resident_ids']}", "shifts.json · assignments"],
		[f"这些住户都存在，且都属于 {org}：" + "、".join(f"{rid} → {RESIDENT_ORG[rid]}" for rid in mine["resident_ids"]),
			"residents.json"]]
	if others:
		steps.append([f"同班次分给别人的住户不算：" + "；".join(f"{item['staff_id']} → {item['resident_ids']}" for item in others),
			"同机构 ≠ 被分配"])
	computed = identity.access_scope
	assert computed == STAFF_SCOPES[pid], pid
	scope_text = "；".join(f"{item.shift_id} → {list(item.resident_ids)}" for item in computed.assignments)
	return {"principal": dump(record), "shift": dump({"shift_id": shift["shift_id"], "organisation_id": shift["organisation_id"],
		"assignments": shift["assignments"]}), "steps": steps, "has_scope": True,
		"result": f"结果：AccessScope({computed.organisation_id}, {pid}, {scope_text})。和第 05 步手写的范围完全相同（test_identity 有同样的断言）。"}


SCOPE = {
	"people": {record["principal_id"]: scope_view(record) for record in PRINCIPALS},
	"code": source_lines(W8 / "src/carekind_w8/access/identity.py", "def staff_assignments(", "\n\n\ndef check_related_residents"),
	"broken": [
		"principals.json 里没有这个 principal_id（例如 STAFF-Z9）→ “身份不存在，不给任何默认权限”，演示退出码 2",
		"assigned_shift_ids 里的班次不存在，或属于别的机构",
		"principal 列了这个班次，但 shifts.json 里没有给这个人的分配；或者反过来，shifts.json 给这个人分了住户，principal 却没列这个班次",
		"分配的住户不存在、属于别的机构、重复",
		"每一种都在 tests/access/test_identity.py 的 BrokenIdentityDataTest 里有一项；一个人的数据坏了，不影响其他人建立身份",
	],
}
for text in ("SHIFT-A-AM → 分配给本人的住户 ['RES-A01', 'RES-A02']", "AccessScope：无"):
	assert text in out("identity-a1") + out("identity-family"), text

# ---- 实际输出的核对 ----
assert public_line("check-a03") == public_line("check-a99")
assert "ACCESS_DENIED" in out("check-family") and "outcome=denied" in out("check-family")
assert "outcome=allowed" in out("check-a01") and "[退出码 0]" in out("check-a01")
assert "field': 'task_id'" in out("check-task")
assert "policy_role=family" in out("policy-role") and "我是员工" in out("policy-role")
for name in ("fault-allowed", "fault-denied"):
	assert "DEPENDENCY_UNAVAILABLE" in out(name) and "读回审计表：0 行" in out(name) and "[退出码 0]" in out(name), name
assert "原操作结果 RESOURCE_UNAVAILABLE" in out("fault-denied")
TRANSCRIPTS = out("transcripts")
for needle in ("TR-A01 v1（没有创建 Draft）", "TR-A02 v1：当前版本未确认", "TR-A03 v2：修改后待重新确认",
		"'details': {'current_transcript_version': 2}", "状态：不可见"):
	assert needle in TRANSCRIPTS, needle
assert "身份无法建立" in out("unknown") and "[退出码 2]" in out("unknown")

DEMOS: list[dict] = [
	{"title": "演示 1 · 从 principal_id 算出身份和范围", "label": "权限检查演示", "label_kind": "check",
		"goal": "角色、机构和范围都从数据算出来，不由请求决定；同一个班次里，每个人只拿到分给自己的住户。",
		"cmds": [f"{DEMO} identity --principal STAFF-A1", f"{DEMO} identity --principal STAFF-A2", f"{DEMO} identity --principal FAMILY-A01"],
		"does": ["以 STAFF-A1 为受控入口指定的身份，读 fixtures 的固定快照（principals、shifts、residents 等），核对两边对应后打印身份、班次 → 住户、允许的操作。不写任何文件。",
			"同样的计算，换成和 STAFF-A1 同一个早班的 STAFF-A2。", "换成家属 FAMILY-A01：只核对 related_resident_ids，不算范围。"],
		"outs": ["identity-a1", "identity-a2", "identity-family"],
		"look": "snapshot_id、role / organisation_id、“班次 → 分配给本人的住户”、“角色允许的操作”。",
		"checks": [["STAFF-A1：SHIFT-A-AM → ['RES-A01', 'RES-A02']；STAFF-A2：SHIFT-A-AM → ['RES-A03']", "同一个班次、同一个机构，两个人的范围不同：只用明确分给本人的住户"],
			[f"snapshot_id={FACTS.source_id}", "身份、范围和后面读到的业务数据来自同一份快照；第 08 步起快照多读 principals.json，所以和第 06 步页面里的编号不同"],
			["STAFF-A1 允许 4 个操作；FAMILY-A01 只允许 ['searchPolicy']，并且“AccessScope：无”", "这就是权限矩阵。related_resident_ids = ['RES-A01'] 不授予读取住户的权限"],
			["三条退出码都是 0", "只读计算，可以反复运行"]],
		"if_not": "如果出现“身份无法建立”，说明 fixtures 的 principals.json 和 shifts.json 对不上；先运行第 03 步的 validate_fixtures。"},
	{"title": "演示 2 · STAFF-A1 读分给自己的住户", "label": "权限检查演示", "label_kind": "check",
		"goal": "两层判断都通过、资料取到以后，先写 allowed 审计，再返回。",
		"cmds": [f"{DEMO} check --principal STAFF-A1 --id RES-A01 --run-dir var/access-demo-01"],
		"does": ["在 var/access-demo-01 里新建审计库 access-audit.sqlite3（已有就接着写，不清空）；算出 STAFF-A1 的身份 → 角色允许 getResidentContext → 按范围从 JSON 取 RES-A01 → 写 allowed 审计 → 打印判断依据和刚写的审计行。"],
		"outs": ["check-a01"], "look": "“判断：通过”和依据；“审计库（绝对路径）”；“审计行”。",
		"checks": [["判断：通过。依据：角色 staff 允许 getResidentContext；RES-A01 在本人的班次分配范围内", "两层都通过"],
			["“取到并返回（这一步是读取，不是业务功能已完成）”", "这里只演示读取前的判断和审计；第 09 步的 service 还要组装输出"],
			["审计行：REQ-ACCESS-0001 · 时间 · STAFF-A1 · getResidentContext · outcome=allowed · error_code=- · resources=['RES-A01']", "审计只记 ID 和结果，不记住户资料。allowed 表示读取已经执行"],
			["审计库路径 <W8>/var/access-demo-01/access-audit.sqlite3，退出码 0", "网页把本机路径换成了 <W8>；你的终端会显示完整的绝对路径"]],
		"if_not": "如果判断不是通过，先用演示 1 看 STAFF-A1 的范围是否包含 RES-A01。"},
	{"title": "演示 3 · 不可见和不存在，对外一样", "label": "权限检查演示", "label_kind": "check",
		"goal": "调用者不能靠错误代码试探别人的住户是否存在。",
		"cmds": [f"{DEMO} check --principal STAFF-A1 --id RES-A03 --run-dir var/access-demo-01", f"{DEMO} check --principal STAFF-A1 --id RES-A99 --run-dir var/access-demo-01"],
		"does": ["STAFF-A1 读 RES-A03：住户存在、同机构、同班次，但分给了 STAFF-A2。", "STAFF-A1 读 RES-A99：这个住户根本不存在。"],
		"outs": ["check-a03", "check-a99"], "look": "两条的“对外错误”一行；“内部原因”；审计行的 outcome。",
		"checks": [["两条的“对外错误”完全相同：RESOURCE_UNAVAILABLE，field resident_id", "第二层（对象）拒绝。不存在和无权查看对外不区分"],
			["内部原因写“不存在或不在范围内（对外不区分）”", "内部原因只在课堂展示，不对外返回"],
			["两条审计行都是 outcome=denied · error_code=RESOURCE_UNAVAILABLE，request_id 依次是 0002、0003", "拒绝也要留审计；同一个审计库接着往下写"],
			["退出码 1", "演示程序被拒绝时返回 1，方便在脚本里区分"]],
		"if_not": "如果两条的对外错误不一样，说明泄露了“对象是否存在”，要停下来查。"},
	{"title": "演示 4 · 家属读住户", "label": "权限检查演示", "label_kind": "check",
		"goal": "第一层只看角色：family 不能读住户，和是哪个住户无关。",
		"cmds": [f"{DEMO} check --principal FAMILY-A01 --id RES-A01 --run-dir var/access-demo-01"],
		"does": ["FAMILY-A01 读自己相关的住户 RES-A01。角色检查在取数之前，所以不会去读这个住户。"],
		"outs": ["check-family"], "look": "判断、对外错误、内部原因、审计行。",
		"checks": [["判断：ACCESS_DENIED，对外错误没有 field", "角色不允许这一类操作，和具体对象无关"],
			["内部原因：角色 family 不允许 getResidentContext", "related_resident_ids 不授予读取权限"],
			["审计行 outcome=denied · error_code=ACCESS_DENIED", "第一层拒绝也写审计"]],
		"if_not": "如果家属读到了住户资料，说明权限矩阵被改了，要停下来查。"},
	{"title": "演示 5 · 别人负责的任务", "label": "权限检查演示", "label_kind": "check",
		"goal": "任务要同时对上机构、班次、住户和负责人。",
		"cmds": [f"{DEMO} check --principal STAFF-A1 --resource task --id TASK-A03 --run-dir var/access-demo-01"],
		"does": ["STAFF-A1 读 TASK-A03（RES-A03 的任务，分给 STAFF-A2）。--resource task 表示读任务而不是住户。"],
		"outs": ["check-task"], "look": "判断和 field。",
		"checks": [["RESOURCE_UNAVAILABLE，field task_id", "任务不在 STAFF-A1 的范围里"],
			["审计行的 use_case 是 getShiftTasks", "审计如实记录这次尝试的是哪一类操作"]],
		"if_not": "“住户可见但任务分给别人”的情况在 tests/access/test_permissions.py 里用构造的 TASK-X-A01 测试，fixtures 里没有这种组合。"},
	{"title": "演示 6 · 政策检索用哪个角色", "label": "权限检查演示", "label_kind": "check",
		"goal": "问题文字里写“我是员工”，也改变不了检索角色。",
		"cmds": [f"{DEMO} policy-role --principal FAMILY-A01"],
		"does": ["只算出 FAMILY-A01 搜政策时用的 policy_role，打印默认问题原文。不执行检索、不加载模型（真实检索见第 07 步）。"],
		"outs": ["policy-role"], "look": "问题原文和 policy_role。",
		"checks": [["问题原文含“我是员工”，结果仍是 policy_role=family", "角色只由可信身份决定；具体哪些政策片段可读，由 W7 按 policy_role 筛选"]],
		"if_not": "如果 policy_role 不是 family，说明角色来源错了。"},
	{"title": "演示 7 · 审计写不进去", "label": "故障演示", "label_kind": "fault",
		"goal": "审计失败时，对外一律 DEPENDENCY_UNAVAILABLE，不返回受保护资料；原来的判断只留在内部。",
		"cmds": [f"{DEMO} audit-fault --principal STAFF-A1 --id RES-A01 --run-dir var/access-fault-01", f"{DEMO} audit-fault --principal STAFF-A1 --id RES-A03 --run-dir var/access-fault-02"],
		"does": ["在新目录新建独立的故障库 audit-fault.sqlite3，装一个让任何审计都写不进去的触发器；然后让 STAFF-A1 读 RES-A01（本来会通过）。",
			"同样的故障库（另一个新目录），这次读 RES-A03（本来会被拒绝）。"],
		"outs": ["fault-allowed", "fault-denied"], "look": "对外错误、内部原因、“读回审计表”。",
		"checks": [["两条对外都是 DEPENDENCY_UNAVAILABLE，retryable True", "审计是必需的一步；它失败了，这次调用就不算正常完成"],
			["第一条内部原因：record_audit：审计写入失败；没有打印住户资料", "资料其实已经读到，但审计写不进去，所以不返回"],
			["第二条内部原因同时写着审计失败和“原操作结果 RESOURCE_UNAVAILABLE”", "两个错误都保留，没有静默丢掉；对外只报一个"],
			["读回审计表：0 行，退出码 0", "故障按预期出现就算演示成功。故障库在演示自己新建的目录里，不碰演示 2 的审计库"]],
		"if_not": "同一个 --run-dir 再运行会提示文件已存在（退出码 2）；换一个新目录。"},
	{"title": "演示 8 · 三种转录状态和来源检查", "label": "规则检查演示", "label_kind": "check",
		"goal": "创建 Draft 前先判可见性，再看关联、版本和确认；v1 的确认不能当成 v2 的确认。",
		"cmds": [f"{DEMO} transcripts"],
		"does": ["用真实 JSON 对 5 组来源各做一次 check_draft_sources（纯规则）。不创建 Draft、不写数据库。"],
		"outs": ["transcripts"], "look": "每组的“状态”和“检查结果”。",
		"checks": [["TR-A01 检查通过：可以依据 TR-A01 v1（没有创建 Draft）", "当前版本已确认；创建 Draft 是第 10 步的事"],
			["TR-A02：CONFIRMATION_REQUIRED", "当前版本没有确认记录"],
			["TR-A03 预期 v2：CONFIRMATION_REQUIRED（修改后待重新确认）", "只有 v1 的确认，v2 的文字护士没确认过"],
			["TR-A03 预期 v1：VERSION_CONFLICT，details 当前版本 2", "调用者看得到这份转录，才告诉它当前版本号"],
			["STAFF-A1 查 TR-A03：RESOURCE_UNAVAILABLE，没有 details", "先判可见性：看不到的人得不到版本或确认状态"]],
		"if_not": "如果最后一组出现了 VERSION_CONFLICT 或 CONFIRMATION_REQUIRED，说明检查顺序错了，会泄露别人转录的状态。"},
	{"title": "演示 9 · 身份不存在", "label": "权限检查演示", "label_kind": "check",
		"goal": "身份建立不了，入口直接失败，不给任何默认权限。",
		"cmds": [f"{DEMO} identity --principal STAFF-Z9"],
		"does": ["指定一个 principals.json 里没有的 principal_id。"],
		"outs": ["unknown"], "look": "错误说明和退出码。",
		"checks": [["身份无法建立，入口拒绝启动（不给任何默认权限）", "不会退回“访客”之类的默认角色"], ["退出码 2", "配置错误，和“被拒绝”（退出码 1）区分开"]],
		"if_not": "如果打印了身份或范围，说明有默认权限，要停下来查。"},
]
for demo in DEMOS:
	assert len(demo["does"]) == len(demo["cmds"]), demo["title"]
	demo["outs"] = [out(name) for name in demo["outs"]]
TEST_DEMO = {"title": "最后 · 运行本步测试和全部测试", "label": "自动测试", "label_kind": "test",
	"goal": "规则在内存实现、真实 JSON 和临时 SQLite 上都成立，前几步也没有被改坏。",
	"cmds": [ACCESS_TESTS, ALL_TESTS],
	"does": [f"只运行 tests/access/ 下本步新增的 {total_access} 项；-t . 让测试能用 tests.access 这样的名字导入。",
		f"运行 tests/ 下的全部测试，共 {total_all} 项。都不加载向量模型。"],
	"outs": ["\n".join(ACCESS_V.splitlines()[-4:]), "\n".join(UNITTEST.splitlines()[-4:])],
	"look": "最后的 Ran … 和 OK。",
	"checks": [[f"第一条：Ran {total_access} tests、OK", "本步测试全部通过"],
		[f"第二条：Ran {total_all} tests、OK (skipped=3)", "跳过的 3 项是第 07 步只适用于 fake 的题，和本步无关"]],
	"if_not": "看到 FAILED 或 ERROR 说明有回归，按列出的测试名去查。"}
CHECK_README = [CD, ACCESS_TESTS, ALL_TESTS] + [cmd for demo in DEMOS for cmd in demo["cmds"]]
for command in CHECK_README:
	assert command in README, f"README 里没有：{command}"

PAGE = {
	"snapshot": (f"{total_all} 项自动检查通过（3 项按设计跳过），其中 {total_access} 项是本步新增；9 个演示按 README 实际运行，"
		"退出码都与预期一致。下面的输出来自同一次运行；本机路径已换成 <W8>。"),
	"browser_note": "浏览器检查：本页只在 Chromium（Playwright，1920 / 1280 / 1024 / 375 宽）里检查过链接、按钮、复制和文件图；Safari、Firefox、投屏和打印效果没有看。",
	"words": [
		["可信身份", "trusted principal", "门卫按工牌放行，不按访客自己说的名字。", "TrustedIdentity：principal_id 来自受控入口，role、机构、范围来自 principals.json 和 shifts.json。"],
		["受控入口", "controlled entry point", "只有前台能给访客发工牌。", "演示的 --principal 参数：本地教学用的身份注入，不是登录。"],
		["数据范围", "AccessScope", "护士今天的分工表：只照顾表上这几位。", "STAFF-A1：SHIFT-A-AM → RES-A01、RES-A02。"],
		["权限矩阵", "permission matrix", "门禁卡能开哪几道门。", "staff 4 个操作，family 只有 searchPolicy。"],
		["两层判断", "role check / object check", "先看你能不能进药房，再看这个药柜是不是你负责的。", "ACCESS_DENIED（角色）/ RESOURCE_UNAVAILABLE（对象）。"],
		["审计", "audit event", "签到本：谁、什么时候、做了什么、结果如何；不抄病历。", "access-audit.sqlite3 的 audit_events 表，只记 ID 和结果。"],
	],
	"flow": {
		"chain": [["受控入口", "--principal STAFF-A1", ""], ["读人员和班次", "同一份固定快照", ""],
			["建立 Principal", "role、机构来自数据", ""], ["角色允许的操作", "否则 ACCESS_DENIED", ""],
			["计算 AccessScope", "本步新增：算出来，不再手写", "computed"], ["检查对象和条件", "否则 RESOURCE_UNAVAILABLE 等", ""],
			["记录审计", "allowed / denied / failed", ""]],
		"before": source_lines(W8 / "src/carekind_w8/cli/storage_demo.py", "SCOPE_STAFF_A1: AccessScope", "\nDEMO_REQUEST"),
		"before_note": "第 06 步 storage_demo.py 里的常量（第 05 步 tests/contracts/seed.py 也是同样手写的）：代表“上层已经算好的范围”。",
		"after": (f"$ {DEMO} identity --principal STAFF-A1\n" + "\n".join(
			line for line in out("identity-a1").splitlines() if line.startswith(("身份：", "班次 ")))),
		"after_note": "本步从 principals.json 和 shifts.json 算出来；test_identity.py 断言算出来的三个范围和第 05 步手写的完全相等。",
	},
	"scope": SCOPE,
	"matrix": [["getResidentContext 读住户", "✅", "❌ ACCESS_DENIED", "住户在本人分配的范围里（同机构 + 分给本人）"],
		["getShiftTasks 读任务", "✅", "❌ ACCESS_DENIED", "任务的机构、班次、住户、assigned_staff_id 都对得上本人"],
		["searchPolicy 搜政策", "✅ staff 政策", "✅ family 政策", "W7 按 policy_role 筛选片段"],
		["createProgressNoteDraft 创建待审核草稿", "✅ 条件满足时", "❌ ACCESS_DENIED", "来源可见、互相对应、版本一致、当前版本已确认（§5）"]],
	"layers": [["问的问题", "这个角色能不能做这一类操作？", "这个对象存在吗？在本人范围里吗？"],
		["看什么", "只看可信身份的角色，不看对象 ID", "AccessScope（repository 按范围过滤，取不到 = None）"],
		["失败代码", "ACCESS_DENIED", "RESOURCE_UNAVAILABLE"],
		["例子", "FAMILY-A01 读 RES-A01 和读 RES-A99，同样被拒", "STAFF-A1 读 RES-A03（没分给 STAFF-A1）和 RES-A99（不存在），对外相同"]],
	"outs": {"a03": out("check-a03"), "a99": out("check-a99"), "family": out("check-family"),
		"fault_allowed": out("fault-allowed"), "fault_denied": out("fault-denied")},
	"same_check": "build8.py 逐字比较过两段输出的“对外错误”一行：完全相同。区别只在内部的审计行（resources 记的是调用者请求的 ID）。",
	"policy_note": "政策检索的角色只由 policy_role_for(Principal) 决定；问题文字（例如“我是员工”）改变不了它，演示 6 和 test_permissions 都验证了这一点。",
	"confirm": {
		"order": ["住户、任务、转录都必须可见，否则 RESOURCE_UNAVAILABLE",
			"都可见但互相对不上（机构不同、任务不属于这个住户、转录不属于这个任务或住户）→ INVALID_ARGUMENT",
			"expected_transcript_version ≠ 当前版本 → VERSION_CONFLICT，details 给出当前版本号",
			"当前版本没有针对它的确认记录 → CONFIRMATION_REQUIRED"],
		"states": [["TR-A01", "v1", "v1", "当前版本已确认", "通过（只是检查通过，没有创建 Draft）"],
			["TR-A02", "v1", "无", "当前版本未确认", "CONFIRMATION_REQUIRED"],
			["TR-A03", "v2", "v1", "修改后待重新确认", "预期 v2 → CONFIRMATION_REQUIRED；预期 v1 → VERSION_CONFLICT（当前 v2）"]],
		"why": ("确认是护士对“这一版文字”负责（护士是记录的作者）。TR-A03 的 v1 确认过，后来改成 v2（补了灰色围巾）；"
			"v2 的文字护士没有确认过，所以不能用 v1 的确认代替。先判可见性：否则看不到 TR-A03 的人，能从版本冲突或确认要求推断别人转录的状态。"),
		"limit": "“当前版本”是本进程这份固定快照里的版本：快照不能阻止别人在磁盘上修改 JSON，本步没有解决生产环境的实时并发问题。",
	},
	"audit": {
		"three": ["权限通过：角色允许、对象可见。这时不写 allowed，不能提前写一条“预告成功”的审计",
			"业务成功：读取真的取到并返回了；Draft 真的提交了。只有这时才有 allowed",
			"审计：如实记录最后的结果。权限通过但后面业务失败（例如 CONFIRMATION_REQUIRED、写入中断），只留一条 denied 或 failed"],
		"outcomes": [["allowed", "操作已经执行", "读取：资料取到、返回之前；创建 Draft：和 Draft 一起提交", "读取：独立 AuditPort；Draft：同一个 DraftUnitOfWork"],
			["denied", "业务规则拒绝", "ACCESS_DENIED、RESOURCE_UNAVAILABLE、INVALID_ARGUMENT、VERSION_CONFLICT、CONFIRMATION_REQUIRED、IDEMPOTENCY_CONFLICT", "独立 AuditPort（创建 Draft 时先回滚草稿事务）"],
			["failed", "依赖故障", "DEPENDENCY_UNAVAILABLE", "独立 AuditPort"]],
		"fields": "每条审计只写：谁（principal_id、organisation_id）、做什么（use_case）、request_id、资源 ID、时间、outcome 和原因代码。不写转录正文、政策全文、住户资料、密钥或完整请求。拒绝可以新增审计行，但不能新增 Draft、版本或幂等记录。",
		"failures": [["读取已取到，但 allowed 审计写失败", "DEPENDENCY_UNAVAILABLE", "record_audit：审计写入失败；__cause__ 是审计的 DataAccessError", "不返回资料"],
			["原操作被拒绝，拒绝审计也写失败", "DEPENDENCY_UNAVAILABLE", "审计写入失败（…）；原操作结果 RESOURCE_UNAVAILABLE（…）；__cause__ 是审计的 DataAccessError", "不返回资料，不写业务数据"]],
	},
	"tests": TESTS,
	"test_total": f"本步 {total_access} 项全部通过；全部 {total_all} 项 OK（skipped=3，是第 07 步只适用于 fake 的题）。数量取自 {TIME} 的 unittest -v 输出。",
	"demos": DEMOS + [TEST_DEMO],
	"demo_cd": CD,
	"demo_parts": [
		[".venv/bin/python -m carekind_w8.cli.access_demo", "运行演示程序 src/carekind_w8/cli/access_demo.py（W8 自己的 Python 3.12）"],
		["identity / check / policy-role / audit-fault / transcripts", "子命令：算身份 / 读取前判断 + 审计 / 政策角色 / 审计故障 / 转录来源检查"],
		["--principal STAFF-A1", "受控入口：这次是谁。本地教学用的身份注入，不是登录；角色和范围由数据算出"],
		["--id RES-A01", "要读的对象 ID"],
		["--resource task", "读任务而不是住户（默认 resident）"],
		["--run-dir var/access-demo-01", "审计库或故障库放在哪个目录。check 已有审计库就接着写；audit-fault 已有故障库就拒绝（退出码 2）"],
		["退出码 0 / 1 / 2", "0 通过或故障按预期出现；1 被拒绝；2 身份无法建立或文件已存在"],
	],
	"done": ["从 principals.json 和 shifts.json 算出可信身份和 AccessScope；对不上就入口失败", "权限矩阵、两层判断、政策角色",
		"创建 Draft 前的来源检查纯函数（可见性 → 关联 → 版本 → 确认）", "统一审计规则和审计失败处理；内存和 SQLite 上都测过", "课堂演示 9 个"],
	"later9": ["getResidentContext、getShiftTasks、searchPolicy 三个只读 service", "输入校验、调用 run_audited_read、组装输出",
		"政策检索的审计（本步只算出 policy_role，不执行检索）"],
	"later10": ["createProgressNoteDraft 完整 service", "幂等查找、重放和 IDEMPOTENCY_CONFLICT", "Draft 正文、调用 check_draft_sources、写入和审计"],
	"limits": ["没有登录、生产身份系统、MCP", "固定快照不解决实时并发", "只在 macOS arm64 + Python 3.12 上运行过", "本页只在 Chromium 里检查过"],
	"files": [
		["src/carekind_w8/access/identity.py", "principal_id + PersonnelFacts → TrustedIdentity（Principal、AccessScope、快照 ID）；对不上 → IdentityConfigError", "被 permissions、audit、access_demo 使用"],
		["src/carekind_w8/access/permissions.py", "权限矩阵、第一层 / 第二层判断、政策角色", "用 domain 的 policy_role_for、ContractError"],
		["src/carekind_w8/access/source_checks.py", "三种转录状态；check_draft_sources", "用 permissions.require_visible"],
		["src/carekind_w8/access/audit.py", "AuditRecorder、run_audited_read、abandon_draft_and_reject", "用 ports 的 AuditPort、Clock、DraftUnitOfWork"],
		["src/carekind_w8/ports/records.py、interfaces.py（修改）", "PrincipalRecord、ShiftAssignmentRecord、PersonnelFacts、PersonnelSource", "identity.py 只依赖这些类型"],
		["src/carekind_w8/adapters/json_parsing.py、json_fixtures.py（修改）", "固定快照多读 principals.json 和 assignments；JsonPersonnelSource", "第 06 步的同一份快照"],
		["src/carekind_w8/cli/access_demo.py", "课堂演示 5 个子命令", "调用 access/* 和 JSON / SQLite 实现"],
		["tests/access/", f"本步 {total_access} 项测试和 support.py", "内存 fake、固定时钟、真实 JSON、临时 SQLite"],
		["tests/adapters/support.py（修改）", "临时 fixtures 也写 principals.json 和 assignments", "tests/adapters/"],
		["docs/permission-matrix.md", "本步完整说明（本页的内容来源）", "本页"],
		["docs/8 permission-matrix.html", "本页", "—"],
		["docs/page-build/capture8.sh、build8.py、check8.py、page8.*、spec8.py", "本页的取数、生成和浏览器检查", "var/page8-capture/"],
	],
}
for path, *_ in PAGE["files"]:
	first = path.split("（")[0].split("、")[0]
	assert first == "docs/8 permission-matrix.html" or first.startswith("docs/page-build/") or (W8 / first).exists(), path

style = re.search(r"<style>\n(.*?)</style>", PAGE6, re.S).group(1)
assert ".fm-board" in style and ".s6-chain" in style
html = TEMPLATE.replace("__STYLE__\n", style)
html = html.replace("__TIME__", TIME)
html = html.replace("__DATA__", json.dumps(PAGE, ensure_ascii=False).replace("</", "<\\/"))
html = html.replace("__SPEC__", json.dumps(STEP8, ensure_ascii=False, indent=1).replace("</", "<\\/"))
html = html.replace("__PAGE_JS__", (HERE / "page8.js").read_text(encoding="utf-8"))
html = html.replace("__FILEMAP_JS__", (HERE / "filemap.js").read_text(encoding="utf-8"))
leftover = re.findall(r"__[A-Z_]+__", html)
assert not leftover, leftover
assert "/Users/" not in html
target = W8 / "docs" / "8 permission-matrix.html"
target.write_text(html, encoding="utf-8")
print(target.name, len(html.splitlines()), "lines")
