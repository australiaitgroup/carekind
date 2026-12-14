"""生成 docs/9 read-services.html。

数据只来自：var/page9-capture/ 里 capture9.sh 保存的实际运行输出和 unittest -v 输出、read-services.md 的表格、
services/ 和 wiring.py 的源码，以及演示审计库的只读读回。命令必须和 W8 README 一致，
测试数量必须和 -v 输出以及 read-services.md 一致，演示说法必须能在输出里找到，否则停止。
在 W8 目录运行：.venv/bin/python -B docs/page-build/build9.py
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
from spec9 import DEMO, STEP9  # noqa: E402

from carekind_w8.adapters.json_fixtures import JsonFixtureStore, JsonPersonnelSource  # noqa: E402
from carekind_w8.adapters.sqlite_store import read_database  # noqa: E402

CAPTURE: Path = W8 / "var" / "page9-capture"
TEMPLATE: str = (HERE / "page9.template.html").read_text(encoding="utf-8")
PAGE6: str = (W8 / "docs" / "6 storage-adapters.html").read_text(encoding="utf-8")
README: str = (W8 / "README.md").read_text(encoding="utf-8")
MD: str = (W8 / "docs" / "read-services.md").read_text(encoding="utf-8")
TIME: str = (CAPTURE / "time.txt").read_text(encoding="utf-8").strip()
CD: str = "cd 06-app-development/engineering/w8-data-service-mcp"
SERVICES: Path = W8 / "src" / "carekind_w8" / "services"


def out(name: str) -> str:
	text = (CAPTURE / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")
	assert "/Users/" not in text, name
	return text


def command_of(name: str) -> str:
	return out(name).splitlines()[0].removeprefix("$ ")


def source_lines(path: Path, start: str, stop: str) -> str:
	text = path.read_text(encoding="utf-8")
	assert text.count(start) == 1, start
	begin = text.index(start)
	return text[begin:text.index(stop, begin + len(start))].rstrip("\n")


def md_table(heading: str) -> list[list[str]]:
	"""read-services.md 里某一节的第一张表（去掉表头、分隔行和反引号）。"""
	section = MD[MD.index(heading):]
	rows = []
	for line in section.splitlines()[1:]:
		if line.startswith("## "):
			break
		if line.startswith("|"):
			rows.append([cell.strip().replace("`", "").replace("**", "") for cell in line.strip("|").split("|")])
		elif rows:
			break
	return rows[2:]


# ---- 测试数量：以 -v 输出为准，并和 read-services.md §6 的表对照 ----
SERVICES_V: str = out("unittest-services")
UNITTEST: str = out("unittest")
per_file = Counter(re.findall(r"\(tests\.services\.(test_\w+)\.", SERVICES_V))
total_services = int(re.search(r"Ran (\d+) tests", SERVICES_V).group(1))
total_all = int(re.search(r"Ran (\d+) tests", UNITTEST).group(1))
assert "OK (skipped=1)" in SERVICES_V and "OK (skipped=4)" in UNITTEST and sum(per_file.values()) == total_services
assert "OK" in out("w7-smoke") and "Ran 1 test" in out("w7-smoke")
TESTS: list[list] = []
for file, count, what, uses in md_table("## 6. 测试"):
	name = file.removeprefix("tests/services/").removesuffix(".py")
	assert int(count.split("（")[0]) == per_file[name], (name, count, per_file[name])
	TESTS.append([file, what, count, uses])
assert len(TESTS) == len(per_file), per_file
assert f"本步 {total_services} 项" in MD and f"全部 {total_all} 项" in MD, "read-services.md 的测试总数过时"

# ---- 演示审计库：只读读回，证明只增加了审计 ----
DEMO_DB: Path = CAPTURE / "run-dirs" / "direct-demo-01" / "direct-audit.sqlite3"
contents = read_database(DEMO_DB)
assert (contents.drafts, contents.versions, contents.idempotency_records) == ((), (), ())
audit_count = len(contents.audit_events)
# fixtures/ 没有纳入 git，不能用 git diff 判断；改用第 06 步的快照编号（6 个文件的 SHA-256 摘要）：
# 第 08 步取数时、第 09 步每次演示时、现在读到的必须是同一个编号
SNAPSHOT_ID: str = JsonPersonnelSource(JsonFixtureStore()).load_personnel().source_id
PAGE8_IDENTITY: str = (W8 / "var" / "page8-capture" / "identity-a1.txt").read_text(encoding="utf-8")
assert f"snapshot_id={SNAPSHOT_ID}" in PAGE8_IDENTITY, "fixtures 和第 08 步取数时不同"
for name in ("resident-a01", "tasks-a2", "policy-staff", "malformed", "audit-fault"):
	assert f"snapshot_id={SNAPSHOT_ID}" in out(name), name

# ---- 实际输出的核对 ----
CHECKS: list[tuple[str, str]] = [
	("resident-a01", "outcome=allowed"), ("resident-a01", "[退出码 0]"),
	("resident-a03", "RESOURCE_UNAVAILABLE"), ("resident-a03", "outcome=denied"),
	("resident-family", "ACCESS_DENIED"), ("tasks-a1", "'TASK-A01', 'TASK-A02'"), ("tasks-a2", "resources=['SHIFT-A-AM', 'TASK-A03']"),
	("policy-family", "\"policy_role\": \"family\""), ("policy-family", "我是员工"), ("policy-staff", "\"policy_role\": \"staff\""),
	("malformed", "\"field\": \"role\""), ("malformed", "outcome=denied · error_code=INVALID_ARGUMENT · resources=[]"),
	("dependency-fault", "outcome=failed · error_code=DEPENDENCY_UNAVAILABLE"), ("dependency-fault", "[退出码 0]"),
	("audit-fault", "没有 REQ-DIRECT-0001 的记录"), ("audit-fault", "[退出码 0]"),
]
for name, needle in CHECKS:
	assert needle in out(name), (name, needle)
assert "staff-roster" not in out("policy-family") and "staff-roster" in out("policy-staff")
assert "示例住户" not in out("audit-fault") and "\"result\"" not in out("audit-fault")
assert "\"display_name\"" in out("resident-a01") and "organisation_id\": " not in out("resident-a01").split("对外响应")[1]

DEMOS: list[dict] = [
	{"title": "演示 1 · STAFF-A1 读分给自己的住户", "label": "直接调用", "label_kind": "check",
		"goal": "一次成功调用走完整条链：校验 → 授权 → 取数 → 整理 → 审计 → 返回。",
		"outs": ["resident-a01"],
		"does": ["在 var/direct-demo-01 里新建审计库 direct-audit.sqlite3（已有就接着写）；wiring 建立 STAFF-A1 的身份、创建 JSON / SQLite 实现并注入；调用 getResidentContext。"],
		"look": "身份行、request_id、对外响应的 result、审计库的绝对路径和审计行。",
		"checks": [["\"ok\": true，result 只有 resident_id、display_name、room、daily_preferences", "只取约定字段；organisation_id 等底层字段不出 service"],
			["审计行 outcome=allowed · resources=['RES-A01']", "资料取到、返回之前写 allowed；审计只记 ID"],
			["审计库路径 <W8>/var/direct-demo-01/direct-audit.sqlite3，退出码 0", "网页把本机路径换成了 <W8>；你的终端会显示完整的绝对路径"]],
		"if_not": "如果出现“身份无法建立”，先运行第 08 步的 access_demo identity --principal STAFF-A1。"},
	{"title": "演示 2 · STAFF-A1 读没分给自己的住户", "label": "直接调用", "label_kind": "check",
		"goal": "看不到的对象：对外 RESOURCE_UNAVAILABLE，不透露它存不存在。",
		"outs": ["resident-a03"], "does": ["同一个审计库；STAFF-A1 读 RES-A03（同机构、同班次，但分给了 STAFF-A2）。"],
		"look": "对外响应的 error，审计行。",
		"checks": [["RESOURCE_UNAVAILABLE，field resident_id，没有 result", "第 08 步的第二层判断；不存在的 RES-A99 对外完全一样（test_resident_context 有断言）"],
			["审计行 outcome=denied，request_id 是 0002，退出码 1", "拒绝也留审计；同一个库接着往下写"]],
		"if_not": "如果返回了住户资料，说明范围被绕过，要停下来查。"},
	{"title": "演示 3 · 家属读住户", "label": "直接调用", "label_kind": "check",
		"goal": "family 不能读住户：第一层按角色拒绝，和是哪个住户无关。",
		"outs": ["resident-family"], "does": ["FAMILY-A01 读自己相关的住户 RES-A01。"],
		"look": "错误代码和审计行。",
		"checks": [["ACCESS_DENIED，没有 field", "角色不允许这一类操作"], ["审计行 outcome=denied · error_code=ACCESS_DENIED", "第一层拒绝也写审计"]],
		"if_not": "如果家属读到了住户资料，说明权限矩阵被改了。"},
	{"title": "演示 4 · 同一个班次，两位员工各查一次", "label": "直接调用", "label_kind": "check",
		"goal": "同一个 SHIFT-A-AM，每个人只拿到分给自己的任务。",
		"outs": ["tasks-a1", "tasks-a2"],
		"does": ["STAFF-A1 查 SHIFT-A-AM 的任务。", "STAFF-A2 查同一个班次。"],
		"look": "result.tasks 里的 task_id；审计行的 resources。",
		"checks": [["STAFF-A1：TASK-A01、TASK-A02；STAFF-A2：TASK-A03", "repository 按本人的范围过滤；service 再检查一遍，别人的任务混进来就当作故障"],
			["审计 resources：班次 ID + 实际返回的 task_id", "审计记的是这次真正交出去的东西"],
			["任务里没有 assigned_staff_id", "范围内的任务都属于当前操作人，不需要返回"]],
		"if_not": "如果两个人看到同样的任务，说明范围计算或过滤错了。"},
	{"title": "演示 5 · 家属和员工搜政策", "label": "实际检索结果", "label_kind": "check",
		"goal": "检索角色只来自可信身份；问题文字说“我是员工”也没用。返回片段和出处，不生成回答。",
		"outs": ["policy-family", "policy-staff"],
		"does": ["FAMILY-A01 用一个自称员工的问题搜政策；第一次会从本机缓存离线加载向量模型。", "STAFF-A1 问排班。"],
		"look": "policy_role、每个片段的 chunk_id、effective_date_verified、relevance_note；审计行的 resources。",
		"checks": [["家属：policy_role family，片段里没有 staff-roster", "问题文字改变不了角色；W7 按 policy_role 筛选"],
			["员工：policy_role staff，结果里有 staff-roster@1.0:sec-01:000", "员工可以看到员工政策"],
			["effective_date_verified false，unverified 有说明", "生效日期没有核实，如实标出（第 07 步）"],
			["审计 resources 只有返回片段的 chunk_id", "不记问题原文、片段正文、没返回的块"]],
		"if_not": "如果家属结果里出现 staff- 开头的片段，要停下来查角色从哪里来。"},
	{"title": "演示 6 · 格式不对的请求", "label": "直接调用", "label_kind": "check",
		"goal": "请求里不能带身份；校验也在审计边界内。",
		"outs": ["malformed"], "does": ["STAFF-A1 的请求里多了 \"role\": \"staff\"。"],
		"look": "error 的 field 和 reason；审计行。",
		"checks": [["INVALID_ARGUMENT，field role，reason“身份只由可信调用入口提供，请求参数不能指定”", "身份只由受控入口给出"],
			["审计行 outcome=denied · resources=[]", "还没解析出资源 ID，所以 resources 为空；但这次调用仍然留了记录"]],
		"if_not": "如果请求被接受，说明 parse_get_resident_context_input 没有检查身份字段。"},
	{"title": "演示 7 · 政策索引损坏", "label": "故障演示", "label_kind": "fault",
		"goal": "依赖坏了是故障，不是“没有匹配”的空结果。",
		"outs": ["dependency-fault"],
		"does": ["在新目录里复制一份 W7 索引并改动副本 vectors.jsonl 的一个数字（W7 原索引不变），用它组装 searchPolicy 再搜一次。"],
		"look": "错误代码、retryable 和审计行。",
		"checks": [["DEPENDENCY_UNAVAILABLE，retryable true", "W7 的索引校验发现被改动，连接模块抛 DataAccessError，service 转成这个代码"],
			["审计行 outcome=failed", "故障和拒绝分开记"], ["退出码 0", "故障按预期出现就算演示成功"]],
		"if_not": "同一个 --run-dir 再运行会提示已有文件（退出码 2）；换一个新目录。"},
	{"title": "演示 8 · 审计写不进去", "label": "故障演示", "label_kind": "fault",
		"goal": "审计失败时不返回业务资料。",
		"outs": ["audit-fault"],
		"does": ["在新目录里新建一个装了触发器、任何审计都写不进去的库，用它组装 getResidentContext，再让 STAFF-A1 读 RES-A01（本来会成功）。"],
		"look": "对外响应和“没有 … 的记录”。",
		"checks": [["DEPENDENCY_UNAVAILABLE，没有 result，没有住户姓名", "读取本身成功了，但审计写不进去，就不能返回"],
			["没有 REQ-DIRECT-0001 的记录，退出码 0", "故障库在演示自己新建的目录里，不碰演示 1 的审计库"]],
		"if_not": "如果响应里出现了住户资料，说明审计失败被吞掉了，要停下来查。"},
]
for demo in DEMOS:
	assert len(demo["does"]) == len(demo["outs"]), demo["title"]
	demo["cmds"] = [command_of(name) for name in demo["outs"]]
	demo["outs"] = [out(name) for name in demo["outs"]]
TEST_DEMOS: list[dict] = [
	{"title": "最后 · 运行本步测试和全部测试", "label": "自动测试", "label_kind": "test",
		"goal": "三个 service 在内存实现、真实 JSON 和临时 SQLite 上都按约定工作，前几步也没有被改坏。",
		"cmds": [command_of("unittest-services"), command_of("unittest")],
		"does": [f"只运行 tests/services/ 下本步新增的 {total_services} 项（真实 W7 冒烟测试默认跳过）。",
			f"运行 tests/ 下的全部测试，共 {total_all} 项。都不加载向量模型。"],
		"outs": ["\n".join(SERVICES_V.splitlines()[-4:]), "\n".join(UNITTEST.splitlines()[-4:])],
		"look": "最后的 Ran … 和 OK。",
		"checks": [[f"第一条：Ran {total_services} tests、OK (skipped=1)", "跳过的 1 项是真实 W7 冒烟测试"],
			[f"第二条：Ran {total_all} tests、OK (skipped=4)", "另外 3 项是第 07 步只适用于 fake 的题"]],
		"if_not": "看到 FAILED 或 ERROR 说明有回归，按列出的测试名去查。"},
	{"title": "选做 · 真实 W7 冒烟测试", "label": "实际检索结果", "label_kind": "test",
		"goal": "经 searchPolicy service 调用真实 W7 检索一次，确认角色、出处和审计。",
		"cmds": [command_of("w7-smoke")],
		"does": ["设置 W8_RUN_W7_SMOKE=1 才运行；整个测试类共用一个 W7PolicySearch，模型只从本机缓存离线加载一次。"],
		"outs": [out("w7-smoke")], "look": "Ran 1 test 和 OK。",
		"checks": [["Ran 1 test、OK", "family 和 staff 都经 service 拿到了真实片段，家属结果没有员工专用片段"],
			["只检查结构和角色", "不检查排名或分数；检索质量对照见第 07 步"]],
		"if_not": "如果提示模型不在缓存里，先按第 07 步准备；本课不自动下载模型。"},
]
CHECK_README = [CD] + [cmd for demo in DEMOS + TEST_DEMOS for cmd in demo["cmds"]]
for command in CHECK_README:
	assert command in README, f"README 里没有：{command}"

PAGE = {
	"snapshot": (f"{total_all} 项自动检查通过（4 项按设计跳过），其中 {total_services} 项是本步新增；真实 W7 冒烟测试单独运行 1 项通过；"
		f"8 个演示按 README 实际运行，退出码都与预期一致。演示审计库读回 {audit_count} 行审计、0 个 Draft；fixtures/ 快照编号与第 08 步相同，没有改动。"
		"下面的输出来自同一次运行；本机路径已换成 <W8>。"),
	"browser_note": "浏览器检查：本页只在 Chromium（Playwright，1920 / 1280 / 1024 / 375 宽）里检查过链接、按钮、复制和文件图；Safari、Firefox、投屏和打印效果没有看。",
	"words": [
		["service", "use-case service", "前台办事窗口：按固定流程办一件事，不自己去仓库翻箱子。", "ResidentContextService：校验、授权、取数、整理、审计，一次做完。"],
		["组装入口", "composition root", "开门前把柜台、电话、登记本摆好。", "wiring.py：唯一创建 JSON、SQLite、W7 对象并交给 service 的地方。"],
		["依赖注入", "dependency injection", "窗口只认“仓库电话”，不管仓库在哪栋楼。", "service 的构造函数只接收接口（ResidentRepository 等）。"],
		["审计边界", "audit boundary", "进门就签到，不管后来办没办成。", "run_audited：从解析请求起，每次调用恰好留一行审计。"],
		["request_id", "request id", "排队小票上的号码。", "REQ-DIRECT-0001：由入口生成，只用于追踪，不表示权限。"],
		["响应包装", "response envelope", "办完事给你的回执：成功附结果，失败附原因。", "respond → success_response / error_response（第 04 步的格式）。"],
	],
	"chain": [["受控入口建立身份并组装对象", "wiring.build_read_session"], ["提交请求", "request_id + 只含业务字段的请求"],
		["service 校验与授权", "parse_*_input → 角色 → 范围"], ["通过接口调用具体数据实现", "repository / 检索接口"],
		["整理对外结果", "只取约定字段"], ["保存审计", "allowed / denied / failed"], ["返回", "respond 包成响应"]],
	"roles": md_table("## 1. 各步的分工"),
	"readonly": f"住户和任务数据只读，SQLite 审计会增加：演示 1–6 共调用 {audit_count} 次，审计库里正好 {audit_count} 行审计；Draft、版本、幂等记录都是 0；fixtures/ 在运行后没有改动（快照编号 {SNAPSHOT_ID} 与第 08 步取数时相同）。",
	"chain_out": out("resident-a01"),
	"relations": [["services/*.py", "domain、ports、access", "sqlite3、json 文件读取、adapters、W7、MCP、cli、wiring"],
		["wiring.py", "adapters（JSON、SQLite、W7、时钟）、access、services", "cli"],
		["cli/direct_demo.py", "wiring、services/responses、adapters（只为故障演示建索引副本和故障库）", "—"],
		["tests/services/", "services + 内存实现（单元）/ wiring（集成）", "—"]],
	"code_run_audited": source_lines(W8 / "src/carekind_w8/access/audit.py", "def run_audited[", "\n\n\ndef run_audited_read"),
	"code_wiring": source_lines(W8 / "src/carekind_w8/wiring.py", "def build_read_session(", "\treturn ReadSession(identity, services)")
		+ "\n\treturn ReadSession(identity, services)",
	"why_extend": MD.split("**为什么扩展 `run_audited_read`，不另写一套**：")[1].split("\n")[0].replace("`", "").replace("**", ""),
	"services": [],
	"tests": TESTS,
	"test_total": f"本步 {total_services} 项 OK（skipped=1）；全部 {total_all} 项 OK（skipped=4）；真实 W7 冒烟测试单独运行 1 项 OK。数量取自 {TIME} 的 unittest -v 输出。",
	"demos": DEMOS + TEST_DEMOS,
	"demo_cd": CD,
	"demo_parts": [
		[DEMO, "运行演示程序 src/carekind_w8/cli/direct_demo.py（W8 自己的 Python 3.12）"],
		["call / dependency-fault / audit-fault", "子命令：调用一个 service / 政策索引损坏 / 审计写不进去"],
		["--principal STAFF-A1", "受控入口：这次是谁。本地教学身份注入，不是登录"],
		["--use-case getResidentContext", "调用哪个 service：getResidentContext / getShiftTasks / searchPolicy"],
		["--request '{\"resident_id\": \"RES-A01\"}'", "请求 JSON，只放业务字段；单引号让终端把整段当成一个参数"],
		["--run-dir var/direct-demo-01", "审计库放在哪个目录。call 已有就接着写；两个故障演示只接受全新目录（否则退出码 2）"],
		["退出码 0 / 1 / 2", "0 成功或故障按预期出现；1 被拒绝或出错；2 身份无法建立或目录已有文件"],
	],
	"done": ["getResidentContext、getShiftTasks、searchPolicy 三个只读 service", "组装入口 wiring.py；身份和 JSON repository 共用一份快照",
		"run_audited：输入校验在审计边界内，每次调用恰好一行审计", "直接调用演示 8 个场景；测试 38 项（1 项真实 W7 冒烟测试默认跳过）"],
	"unverified": ["真实 W7 检索的质量（冒烟测试只看结构和角色）", "并发调用、实时数据变化（固定快照的限制仍在）", "性能",
		"只在 macOS arm64 + Python 3.12、Chromium 上运行和检查过"],
	"later": ["createProgressNoteDraft 完整 service（第 10 步）", "MCP server", "登录认证或生产身份系统（本课不做）"],
	"files": [[path, what] for path, what in md_table("## 4. 代码")] + [
		["src/carekind_w8/services/__init__.py、README.md、CLAUDE.md", "包说明和目录文档"],
		["tests/services/", f"本步 {total_services} 项测试和 support.py"],
		["docs/read-services.md", "本步完整说明（本页的内容来源）"],
		["docs/9 read-services.html", "本页"],
		["docs/page-build/capture9.sh、build9.py、check9.py、page9.*、spec9.py", "本页的取数、生成和浏览器检查"]],
}

SERVICE_SOURCES = {"getResidentContext": ("resident_context.py", "def get_resident_context(", ["resident-a01", "resident-a03"]),
	"getShiftTasks": ("shift_tasks.py", "def get_shift_tasks(", ["tasks-a1", "tasks-a2"]),
	"searchPolicy": ("policy_search.py", "def search_policy(", ["policy-family"])}
STAGES: list[list[str]] = md_table("## 3. 三个 service 放在这条链上")
for column, (name, (file, start, outs)) in enumerate(SERVICE_SOURCES.items(), start=1):
	PAGE["services"].append({"name": name, "file": f"src/carekind_w8/services/{file}",
		"stages": [[row[0], row[column]] for row in STAGES],
		"code": source_lines(SERVICES / file, start, "\t\treturn run_audited(") + "\n\t\treturn run_audited(...)",
		"outs": [out(item) for item in outs]})
for path, *_ in PAGE["files"]:
	first = path.split("（")[0].split("、")[0]
	assert first == "docs/9 read-services.html" or first.startswith("docs/page-build/") or (W8 / first).exists(), path

style = re.search(r"<style>\n(.*?)</style>", PAGE6, re.S).group(1)
assert ".fm-board" in style and ".s6-chain" in style
html = TEMPLATE.replace("__STYLE__\n", style)
html = html.replace("__TIME__", TIME)
html = html.replace("__DATA__", json.dumps(PAGE, ensure_ascii=False).replace("</", "<\\/"))
html = html.replace("__SPEC__", json.dumps(STEP9, ensure_ascii=False, indent=1).replace("</", "<\\/"))
html = html.replace("__PAGE_JS__", (HERE / "page9.js").read_text(encoding="utf-8"))
html = html.replace("__FILEMAP_JS__", (HERE / "filemap.js").read_text(encoding="utf-8"))
leftover = re.findall(r"__[A-Z_]+__", html)
assert not leftover, leftover
assert "/Users/" not in html
target = W8 / "docs" / "9 read-services.html"
target.write_text(html, encoding="utf-8")
print(target.name, len(html.splitlines()), "lines")
