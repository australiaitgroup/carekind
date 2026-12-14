"""生成 docs/10 create-draft-service.html。

数据只来自：var/page10-capture/ 里 capture10.sh 保存的实际运行输出和 unittest -v 输出、create-draft-service.md 的表格、
services/create_draft.py、wiring.py 的源码，以及演示库的只读读回。命令必须和 W8 README 一致，
测试数量必须和 -v 输出以及 create-draft-service.md 一致，演示说法必须能在输出里找到，否则停止。
在 W8 目录运行：.venv/bin/python -B docs/page-build/build10.py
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
from spec10 import DEMO, STEP10  # noqa: E402

from carekind_w8.adapters.json_fixtures import JsonFixtureStore, JsonPersonnelSource  # noqa: E402
from carekind_w8.adapters.sqlite_store import read_database  # noqa: E402
from carekind_w8.services.draft_body import transcript_text_sha256  # noqa: E402

CAPTURE: Path = W8 / "var" / "page10-capture"
TEMPLATE: str = (HERE / "page10.template.html").read_text(encoding="utf-8")
PAGE6: str = (W8 / "docs" / "6 storage-adapters.html").read_text(encoding="utf-8")
README: str = (W8 / "README.md").read_text(encoding="utf-8")
MD: str = (W8 / "docs" / "create-draft-service.md").read_text(encoding="utf-8")
TIME: str = (CAPTURE / "time.txt").read_text(encoding="utf-8").strip()
CD: str = "cd 06-app-development/engineering/w8-data-service-mcp"
SRC: Path = W8 / "src" / "carekind_w8"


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


def clean(cell: str) -> str:
	return cell.strip().replace("`", "").replace("**", "")


def md_table(heading: str) -> list[list[str]]:
	"""create-draft-service.md 里某个标题之后的第一张表（去掉表头、分隔行、反引号和加粗）。"""
	section = MD[MD.index(heading):]
	rows = []
	for line in section.splitlines()[1:]:
		if line.startswith("## "):
			break
		if line.startswith("|"):
			rows.append([clean(cell) for cell in line.strip().strip("|").split("|")])
		elif rows:
			break
	return rows[2:]


def md_paragraph(prefix: str) -> str:
	line = next(line for line in MD.splitlines() if line.startswith(prefix))
	return clean(line.removeprefix(prefix))


def md_bullets(heading: str) -> list[str]:
	section = MD[MD.index(heading):].split("\n\n", 2)[1]
	return [clean(line.removeprefix("- ")) for line in section.splitlines() if line.startswith("- ")]


# ---- 测试数量：以 -v 输出为准，并和 create-draft-service.md §8 的表对照 ----
DRAFTS_V: str = out("unittest-drafts")
UNITTEST: str = out("unittest")
per_file = Counter(re.findall(r"\(tests\.drafts\.(test_\w+)\.", DRAFTS_V))
all_per_file = Counter(re.findall(r"\((?:tests\.)?([\w.]+)\.\w+Test\w*\.test_", UNITTEST))
total_drafts = int(re.search(r"Ran (\d+) tests", DRAFTS_V).group(1))
total_all = int(re.search(r"Ran (\d+) tests", UNITTEST).group(1))
assert DRAFTS_V.rstrip().endswith("OK\n[退出码 0]") or "\nOK\n" in DRAFTS_V
assert "OK (skipped=4)" in UNITTEST and sum(per_file.values()) == total_drafts
TESTS: list[list[str]] = []
for file, count, what, uses in md_table("## 8. 测试"):
	name = file.split("（")[0].removesuffix(".py")
	expected = int(count.split("（")[0])
	if name.startswith("tests/drafts/"):
		assert expected == per_file[name.removeprefix("tests/drafts/")], (name, count)
	else:
		assert expected == all_per_file[name.replace("/", ".").removeprefix("tests.")], (name, count, all_per_file)
	TESTS.append([file, what, count, uses])
assert len([row for row in TESTS if row[0].startswith("tests/drafts/")]) == len(per_file), per_file
assert f"本步 `tests/drafts/` {total_drafts} 项" in MD and f"全部 {total_all} 项" in MD, "create-draft-service.md 的测试总数过时"
assert f"本步 {total_drafts} 项 `OK`" in README and f"实测 {total_all} 项" in README, "README 的测试总数过时"

# ---- 演示库：只读读回 ----
RUN_DIRS: Path = CAPTURE / "run-dirs"
demo = read_database(RUN_DIRS / "draft-demo-01" / "drafts.sqlite3")
assert (len(demo.drafts), len(demo.versions), len(demo.idempotency_records), len(demo.audit_events)) == (1, 1, 1, 8)
draft, version, idem = demo.drafts[0], demo.versions[0], demo.idempotency_records[0]
assert (draft.status, draft.review_required, draft.current_version) == ("draft", True, 1)
assert [event.outcome for event in demo.audit_events].count("allowed") == 2
snapshot = JsonFixtureStore().load()
tr_a01 = snapshot.transcripts["TR-A01"]
TEXT_HASH: str = transcript_text_sha256(tr_a01.versions[0].text)
assert TEXT_HASH in version.body and tr_a01.versions[0].text in version.body
assert idem.request_fingerprint not in version.body and TEXT_HASH != idem.request_fingerprint
for fault_dir in ("draft-fault-01", "draft-fault-02"):
	contents = read_database(RUN_DIRS / fault_dir / "drafts.sqlite3")
	assert (contents.drafts, contents.versions, contents.idempotency_records) == ((), (), ())
	assert [event.outcome for event in contents.audit_events] == ["failed"]
# fixtures/ 没有纳入 git：用第 06 步的快照编号确认和第 08、09 步取数时是同一份
SNAPSHOT_ID: str = JsonPersonnelSource(JsonFixtureStore()).load_personnel().source_id
assert f"snapshot_id={SNAPSHOT_ID}" in (W8 / "var" / "page9-capture" / "resident-a01.txt").read_text(encoding="utf-8")
for name in ("create", "replay", "conflict", "family", "fault-add-draft"):
	assert f"snapshot_id={SNAPSHOT_ID}" in out(name), name

# ---- 实际输出的核对 ----
CHECKS: list[tuple[str, str]] = [
	("create", "draft_id=DRAFT-DB-0001 · is_replay=False"), ("create", "Draft：0 → 1（+1）"), ("create", "[退出码 0]"),
	("replay", "draft_id=DRAFT-DB-0001 · is_replay=True"), ("replay", "Draft：1 → 1（+0）"), ("replay", "审计行：1 → 2（+1）"),
	("replay", "'idempotent-replay'"), ("conflict", "IDEMPOTENCY_CONFLICT"), ("conflict", "防重复提交记录：1 → 1（+0）"),
	("unconfirmed", "CONFIRMATION_REQUIRED"), ("reconfirm", "CONFIRMATION_REQUIRED"),
	("old-version", "VERSION_CONFLICT"), ("old-version", "\"current_transcript_version\": 2"),
	("other-staff", "RESOURCE_UNAVAILABLE"), ("family", "ACCESS_DENIED"),
	("show", "status=draft · review_required=True"), ("show-final", "审计行 8"),
	("fault-success-audit", "outcome=failed"), ("fault-success-audit", "Draft：0 → 0（+0）"), ("fault-success-audit", "[退出码 0]"),
	("fault-add-draft", "outcome=failed"), ("fault-add-draft", "[退出码 0]"),
]
for name, needle in CHECKS:
	assert needle in out(name), (name, needle)
create_created = re.search(r'"created_at": "([^"]+)"', out("create")).group(1)
assert f'"created_at": "{create_created}"' in out("replay"), "重放的 created_at 应和第一次相同"
assert "current_transcript_version" not in out("other-staff") and "\"body\"" not in out("create")
for name in ("unconfirmed", "reconfirm", "old-version", "other-staff", "family"):
	assert "Draft：1 → 1（+0）" in out(name), name

DEMOS: list[dict] = [
	{"title": "演示 1 · STAFF-A1 依据已确认的 TR-A01 第 1 版创建草稿", "label": "直接调用", "label_kind": "check",
		"goal": "一次成功创建走完整条链：输入与角色 → 防重复提交判断 → 读来源并检查 → 生成正文 → 四类记录一起提交 → 返回。",
		"outs": ["create"],
		"does": ["在 var/draft-demo-01 里新建 drafts.sqlite3；wiring 建立 STAFF-A1 的身份、创建 JSON repository 和 SqliteDraftStore 并注入；调用 createProgressNoteDraft。"],
		"look": "对外响应的 result、draft_id 和 is_replay、四类记录数的变化、审计行、数据库的绝对路径。",
		"checks": [["status draft、review_required true、draft_version 1、is_replay false", "只创建待人工审核的草稿；没有审核人"],
			["Draft、版本、防重复提交记录、审计行都是 +1", "四类记录在同一个事务里提交"],
			["响应里没有正文或哈希", "对外格式和第 04 步一样；正文要用演示 2 只读查看"],
			["数据库路径 <W8>/var/draft-demo-01/drafts.sqlite3，退出码 0", "网页把本机路径换成了 <W8>；你的终端会显示完整的绝对路径"]],
		"if_not": "如果出现“身份无法建立”，先运行第 08 步的 access_demo identity --principal STAFF-A1。"},
	{"title": "演示 2 · 查看库里存了什么", "label": "教学取证视图", "label_kind": "check",
		"goal": "看存下的正文、来源、状态和四类记录数。这是只读的取证视图，不是新的业务接口。",
		"outs": ["show"], "does": ["用只读连接打开演示 1 的库，原样打印。不经过 service，不改任何东西。"],
		"look": "正文的来源信息和最后的原文；四类记录数。",
		"checks": [["正文开头是“待人工审核……不是正式护理记录”", "固定模板，没有调用模型"],
			["来源信息只有 ID、确认人和时间、原文 SHA-256", "不写任务标题或住户资料，不把任务写成已做的护理动作"],
			["最后一段和 TR-A01 第 1 版原文一字不差", "逐字照录；哈希可以用原文重新算出来核对"]],
		"if_not": "如果正文里出现了诊断、建议或原文没有的事实，要停下来查模板。"},
	{"title": "演示 3 · 另一个进程重放同一个请求", "label": "直接调用", "label_kind": "check",
		"goal": "同一个 key、同样的内容再来一次：返回第一次的结果，不创建第二份。",
		"outs": ["replay"], "does": ["命令和演示 1 完全一样；这是一个新的进程，状态只在数据库文件里。"],
		"look": "draft_id、created_at、is_replay；四类记录数；审计行的 resources。",
		"checks": [["同一个 DRAFT-DB-0001 和 created_at，只有 is_replay 变成 true", "返回的是第一次存下的结果"],
			["Draft、版本、防重复提交记录都是 +0，审计 +1", "重放不增加业务记录，但留一行审计"],
			["resources 末尾是 idempotent-replay", "审计标明这不是第二次创建"]],
		"if_not": "如果出现 DRAFT-DB-0002，说明防重复提交判断没有生效。"},
	{"title": "演示 4 · 同一个 key、不同内容", "label": "直接调用", "label_kind": "check",
		"goal": "key 沿用演示 1，内容换成 TR-A02：报冲突，不再检查新来源。",
		"outs": ["conflict"], "does": ["STAFF-A1 用演示 1 的 key 请求 TR-A02。"],
		"look": "错误代码和 field；四类记录数。",
		"checks": [["IDEMPOTENCY_CONFLICT，field idempotency_key", "同一个 key 只能代表一次创建"],
			["不是 CONFIRMATION_REQUIRED", "TR-A02 其实没确认，但冲突判断在读取来源之前，不去看它"],
			["业务记录 +0，审计 denied", "拒绝也留审计"]],
		"if_not": "如果报的是 CONFIRMATION_REQUIRED，说明重放判断被放到了来源检查之后。"},
	{"title": "演示 5 · 未确认、需要重新确认、旧版本", "label": "直接调用", "label_kind": "check",
		"goal": "只有当前版本已确认的转录才能创建草稿；版本对不上要说明当前版本。",
		"outs": ["unconfirmed", "reconfirm", "old-version"],
		"does": ["STAFF-A1 请求 TR-A02（第 1 版没有确认）。", "STAFF-A2 请求 TR-A03 第 2 版（只有第 1 版确认过）。",
			"STAFF-A2 按旧的第 1 版请求 TR-A03。"],
		"look": "三个错误代码；旧版本那次的 details。",
		"checks": [["TR-A02、TR-A03 第 2 版：CONFIRMATION_REQUIRED", "改过的转录要重新确认才能用"],
			["按第 1 版：VERSION_CONFLICT，current_transcript_version 2", "STAFF-A2 看得到 TR-A03，所以可以告诉它当前版本"],
			["业务记录都是 +0", "被拒绝时什么都不写"]],
		"if_not": "如果按第 1 版创建成功了，说明版本检查被跳过。"},
	{"title": "演示 6 · 不是本人的任务、家属", "label": "直接调用", "label_kind": "check",
		"goal": "看不到的来源不透露任何信息；家属不能创建草稿。",
		"outs": ["other-staff", "family"],
		"does": ["STAFF-A1 请求 TR-A03（TASK-A03 分给了 STAFF-A2）。", "FAMILY-A01 用演示 1 的请求。"],
		"look": "错误代码和 details。",
		"checks": [["STAFF-A1：RESOURCE_UNAVAILABLE，没有 current_transcript_version", "看不到时不透露版本或确认状态"],
			["家属：ACCESS_DENIED", "第一层按角色拒绝"], ["业务记录 +0", "—"]],
		"if_not": "如果 STAFF-A1 的响应里出现了版本号，说明可见性检查顺序错了。"},
	{"title": "演示 7 · 再看一次库", "label": "教学取证视图", "label_kind": "check",
		"goal": "前面八次调用之后，库里仍然只有一份草稿。",
		"outs": ["show-final"], "does": ["只读打开同一个库。"],
		"look": "四类记录数和全部审计行。",
		"checks": [["Draft 1 · 版本 1 · 防重复提交记录 1 · 审计行 8", "只有演示 1 写了业务记录"],
			["2 行 allowed（1 行带重放标记）、6 行 denied", "每次调用恰好一行审计"]],
		"if_not": "如果 Draft 多于 1，说明某次拒绝或重放留下了记录。"},
	{"title": "演示 8 · 草稿事务里某一步写不进去", "label": "故障演示", "label_kind": "fault",
		"goal": "任何一步失败，四类记录都不留下；失败审计在草稿事务结束后单独写。",
		"outs": ["fault-success-audit", "fault-add-draft"],
		"does": ["新目录里新建一个库，装上“成功审计写不进去”的触发器，再创建演示 1 的草稿。",
			"另一个新目录，装上“Draft 写不进去”的触发器。"],
		"look": "错误代码、四类记录数、审计行。",
		"checks": [["DEPENDENCY_UNAVAILABLE", "存储故障，可以稍后重试"],
			["Draft、版本、防重复提交记录都是 +0", "成功审计写不进去，草稿也一起撤销：没有“半份草稿”"],
			["审计只有 1 行 failed，退出码 0", "故障按预期出现就算演示成功；故障库在演示自己新建的目录里"]],
		"if_not": "同一个 --run-dir 再运行会提示已有文件（退出码 2）；换一个新目录。"},
]
for item in DEMOS:
	assert len(item["does"]) == len(item["outs"]), item["title"]
	item["cmds"] = [command_of(name) for name in item["outs"]]
	item["outs"] = [out(name) for name in item["outs"]]
TEST_DEMO: dict = {"title": "最后 · 运行本步测试和全部测试", "label": "自动测试", "label_kind": "test",
	"goal": "createProgressNoteDraft 在内存实现、真实 JSON 和临时 SQLite 上都按约定工作，前几步也没有被改坏。",
	"cmds": [command_of("unittest-drafts"), command_of("unittest")],
	"does": [f"只运行 tests/drafts/ 下本步新增的 {total_drafts} 项（含真实 SQLite 的两个连接、两个进程竞争）。",
		f"运行 tests/ 下的全部测试，共 {total_all} 项。都不加载向量模型。"],
	"outs": ["\n".join(DRAFTS_V.splitlines()[-4:]), "\n".join(UNITTEST.splitlines()[-4:])],
	"look": "最后的 Ran … 和 OK。",
	"checks": [[f"第一条：Ran {total_drafts} tests、OK", "本步全部通过"],
		[f"第二条：Ran {total_all} tests、OK (skipped=4)", "跳过的 4 项是第 07 步只适用于 fake 的题和第 09 步的真实 W7 冒烟测试"]],
	"if_not": "看到 FAILED 或 ERROR 说明有回归，按列出的测试名去查。"}
CHECK_README = [CD] + [cmd for item in DEMOS + [TEST_DEMO] for cmd in item["cmds"]]
for command in CHECK_README:
	assert command in README, f"README 里没有：{command}"

concept_rows = md_table("### 3.1")
PAGE = {
	"snapshot": (f"{total_all} 项自动检查通过（4 项按设计跳过），其中 {total_drafts} 项是本步新增；"
		f"8 个演示（{sum(len(item['cmds']) for item in DEMOS)} 条命令）按 README 实际运行，退出码都与预期一致。"
		f"演示库读回 1 个 Draft、1 个版本、1 条防重复提交记录、{len(demo.audit_events)} 行审计；两个故障库都没有业务记录、各 1 行 failed。"
		f"fixtures/ 快照编号 {SNAPSHOT_ID} 与第 09 步相同，没有改动。没有加载任何模型。下面的输出来自同一次运行；本机路径已换成 <W8>。"),
	"browser_note": "浏览器检查：本页只在 Chromium（Playwright，1920 / 1280 / 1024 / 375 宽）里检查过链接、按钮、复制和文件图；Safari、Firefox、投屏和打印效果没有看。",
	"words": [
		["业务服务", "use-case service", "办事窗口：先看你能不能办，再把手续一次办完。", "CreateDraftService：检查身份、防重复、来源，再一起保存四类记录。"],
		["幂等", "idempotency", "同一张取号单再按一次，还是原来的号。", "同一个 key、同样内容再来：返回原来的 DRAFT-DB-0001，is_replay=true。"],
		["重放", "replay", "回执丢了，凭单号补打一张，不是再办一次。", "第一次的结果原样返回，只有 is_replay 变成 true；审计带 idempotent-replay 标记。"],
		["指纹", "request fingerprint", "把申请表内容拍成一张照片，用来比对两张表是否一样。", "四个字段（住户、任务、转录、期望版本）的 SHA-256，不含 key。"],
		["原子保存", "atomic commit", "四份文件装进同一个信封寄出：要么都到，要么都没寄。", "DraftUnitOfWork：Draft、版本、防重复提交记录、成功审计一起提交或一起撤销。"],
		["待人工审核", "review required", "老师批改前的作业草稿，不算成绩。", "status=draft、review_required=true；本步不做确认或发布。"],
	],
	"split": md_table("## 1. 第 06 步和第 10 步的分工"),
	"chain": [["受控入口建立身份并组装对象", "wiring.build_draft_session"], ["输入与角色检查", "parse_*_input → family 拒绝"],
		["防重复提交判断", "机构 + 主体 + 用例 + key"], ["读取并检查来源", "可见 → 关联 → 版本 → 已确认"],
		["确定性生成正文", "draft_body 固定模板"], ["原子保存", "四类记录一起提交"], ["返回创建结果", "respond 包成响应"]],
	"order_note": md_paragraph("**重放判断在重新读取来源之前**："),
	"chain_out": out("create"),
	"concept": concept_rows,
	"concept_note": MD.split("### 3.1")[1].split("\n\n")[2].strip(),
	"stored_body": version.body,
	"versions": md_bullets("### 3.2"),
	"keys": md_table("### 3.3"),
	"key_values": [["idempotency_key", idem.scope.idempotency_key, f"作用域：{idem.scope.organisation_id} + {idem.scope.principal_id} + {idem.scope.use_case}"],
		["request_fingerprint", idem.request_fingerprint, "存在防重复提交记录里；不出现在正文里"],
		["转录原文 SHA-256（UTF-8）", TEXT_HASH, "写在正文的来源信息里；拿 TR-A01 第 1 版原文重新计算，结果相同"]],
	"cases": md_table("## 4. 首次创建、重放、冲突"),
	"race_note": md_paragraph("**两个调用同时提交同一个 key**："),
	"case_outs": [["首次创建", out("create")], ["重放", out("replay")], ["冲突", out("conflict")]],
	"four": [clean(line.split(". ", 1)[1]) for line in MD.split("## 5.")[1].splitlines() if re.match(r"\d\. ", line)],
	"outcomes": md_table("### 成功、拒绝、故障各留下什么"),
	"code_stage": source_lines(SRC / "services/create_draft.py", "\tdef _stage(", "\n\n\tdef _reread_taken_key"),
	"fault_out": out("fault-success-audit"),
	"code_files": md_table("## 6. 代码"),
	"reuse_note": md_paragraph("**复用，不重写**："),
	"code_service": source_lines(SRC / "services/create_draft.py", "\tdef create_progress_note_draft(", "\n\n\tdef _attempt(")
		+ "\n\n\t# ……（_attempt：草稿事务的 with，以及 IdempotencyKeyTaken 的处理）\n\n"
		+ source_lines(SRC / "services/create_draft.py", "\tdef _create_in(", "\n\n\tdef _stage("),
	"code_wiring": source_lines(SRC / "wiring.py", "def build_draft_session(", "\treturn DraftSession(identity, service)")
		+ "\n\treturn DraftSession(identity, service)",
	"snapshot_limit": md_paragraph("**固定快照的限制**："),
	"tests": TESTS,
	"test_total": f"本步 {total_drafts} 项 OK；全部 {total_all} 项 OK（skipped=4）。数量取自 {TIME} 的 unittest -v 输出。没有加载 W7 模型。",
	"demos": DEMOS + [TEST_DEMO],
	"demo_cd": CD,
	"demo_parts": [
		[DEMO, "运行演示程序 src/carekind_w8/cli/draft_demo.py（W8 自己的 Python 3.12）"],
		["create / show / fault", "子命令：创建草稿 / 只读查看库 / 草稿事务里某一步写不进去"],
		["--principal STAFF-A1", "受控入口：这次是谁。本地教学身份注入，不是登录"],
		["--request '{\"resident_id\": …, \"idempotency_key\": …}'", "请求 JSON：住户、任务、转录、期望的转录版本、防重复提交 key；单引号让终端把整段当成一个参数"],
		["--run-dir var/draft-demo-01", "数据库放在哪个目录。create 已有就接着写；fault 只接受全新目录（否则退出码 2）"],
		["--point add_success_audit", "fault 用：让哪一步写不进去（add_draft / add_draft_version / add_success_audit）"],
		["退出码 0 / 1 / 2", "0 成功或故障按预期出现；1 被拒绝或出错；2 身份无法建立或目录已有文件"],
	],
	"done": [clean(line) for line in md_bullets("## 9.")[:1]] + [
		"重放、冲突、提交时 key 竞争（两个连接、两个进程）都有测试", f"课堂演示 8 个场景；本步测试 {total_drafts} 项"],
	"unverified": ["生产环境里转录被实时修改时的并发（固定 JSON 快照的限制）", "多于两个调用同时竞争", "性能",
		"只在 macOS arm64 + Python 3.12、Chromium 上运行和检查过"],
	"later": ["MCP server", "人工审核、确认、发布（本课程不在这里做）", "登录认证或生产身份系统（本课不做）"],
	"files": [
		["src/carekind_w8/services/create_draft.py", "CreateDraftService：检查顺序、重放、冲突、提交时的 key 竞争"],
		["src/carekind_w8/services/draft_body.py", "固定模板正文和原文 SHA-256"],
		["src/carekind_w8/access/audit.py（修改）", "新增 REPLAY_MARK、record_draft_replay"],
		["src/carekind_w8/wiring.py（修改）", "新增 DraftSession、build_draft_session"],
		["src/carekind_w8/cli/draft_demo.py", "课堂演示：create、show、fault"],
		["tests/drafts/", f"本步 {total_drafts} 项测试、support.py、sqlite_race.py"],
		["tests/services/test_services_boundaries.py（修改）", "依赖边界也检查 create_draft、draft_body"],
		["docs/create-draft-service.md", "本步完整说明（本页的内容来源）"],
		["docs/10 create-draft-service.html", "本页"],
		["docs/page-build/capture10.sh、build10.py、check10.py、page10.*、spec10.py", "本页的取数、生成和浏览器检查"]],
}
for path, _ in PAGE["files"]:
	first = path.split("（")[0].split("、")[0]
	assert first == "docs/10 create-draft-service.html" or first.startswith("docs/page-build/") or (W8 / first).exists(), path
for key in ("split", "concept", "keys", "cases", "outcomes", "code_files", "versions", "four"):
	assert PAGE[key], key

style = re.search(r"<style>\n(.*?)</style>", PAGE6, re.S).group(1)
assert ".fm-board" in style and ".s6-chain" in style
html = TEMPLATE.replace("__STYLE__\n", style)
html = html.replace("__TIME__", TIME)
html = html.replace("__DATA__", json.dumps(PAGE, ensure_ascii=False).replace("</", "<\\/"))
html = html.replace("__SPEC__", json.dumps(STEP10, ensure_ascii=False, indent=1).replace("</", "<\\/"))
html = html.replace("__PAGE_JS__", (HERE / "page10.js").read_text(encoding="utf-8"))
html = html.replace("__FILEMAP_JS__", (HERE / "filemap.js").read_text(encoding="utf-8"))
leftover = re.findall(r"__[A-Z_]+__", html)
assert not leftover, leftover
assert "/Users/" not in html
target = W8 / "docs" / "10 create-draft-service.html"
target.write_text(html, encoding="utf-8")
print(target.name, len(html.splitlines()), "lines")
