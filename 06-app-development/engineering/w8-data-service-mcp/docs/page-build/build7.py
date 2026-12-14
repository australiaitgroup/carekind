"""生成 docs/7 w7-policy-bridge.html。

数据只来自：var/page7-capture/ 里 capture7.sh 保存的实际运行输出、unittest -v 输出、变异检查输出、
W8 和 W7 的源码片段、W7 的政策原文。命令必须和 W8 README 一致，测试数量必须和 -v 输出一致，否则停止。
在 W8 目录运行：.venv/bin/python docs/page-build/build7.py
"""

import json
import re
import sys
from pathlib import Path

HERE: Path = Path(__file__).resolve().parent
W8: Path = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(W8))
from spec7 import RUN_TESTS, STEP7  # noqa: E402
from tests.contracts import seed  # noqa: E402

W7: Path = W8.parent / "w7-policy-rag"
CAPTURE: Path = W8 / "var" / "page7-capture"
TEMPLATE: str = (HERE / "page7.template.html").read_text(encoding="utf-8")
PAGE6: str = (W8 / "docs" / "6 storage-adapters.html").read_text(encoding="utf-8")
README: str = (W8 / "README.md").read_text(encoding="utf-8")
MD: str = (W8 / "docs" / "w7-policy-bridge.md").read_text(encoding="utf-8")
TIME: str = (CAPTURE / "time.txt").read_text(encoding="utf-8").strip()
CD: str = "cd 06-app-development/engineering/w8-data-service-mcp"
DEMO: str = ".venv/bin/python -m carekind_w8.cli.policy_demo"
ALL_TESTS: str = ".venv/bin/python -m unittest discover -s tests -v"


def out(name: str) -> str:
	text = (CAPTURE / f"{name}.txt").read_text(encoding="utf-8").rstrip("\n")
	assert "/Users/" not in text, name
	return text


def source_lines(path: Path, start: str, stop: str) -> str:
	"""从源码里截出一段（含 start 行，不含 stop）。"""
	text = path.read_text(encoding="utf-8")
	assert text.count(start) == 1, start
	begin = text.index(start)
	return text[begin:text.index(stop, begin + len(start))].rstrip("\n")


def mapping_tail() -> str:
	"""转换模块从 check_unverified_notes 到文件末尾（含 to_policy_search_result）。"""
	text = (W8 / "src/carekind_w8/adapters/w7_policy_mapping.py").read_text(encoding="utf-8")
	return text[text.index("def check_unverified_notes("):].rstrip("\n")


def check_readme(commands: list[str]) -> None:
	for command in commands:
		assert command in README, f"README 里没有：{command}"


# ---- 实际运行结果 ----
RAW: dict = json.loads((CAPTURE / "raw-w7.json").read_text(encoding="utf-8"))
COMPARE: dict = json.loads((CAPTURE / "run-dirs" / "policy-compare-01" / "compare.json").read_text(encoding="utf-8"))
COMPARE_OTHER: dict = json.loads((CAPTURE / "run-dirs" / "policy-compare-02" / "compare.json").read_text(encoding="utf-8"))
assert COMPARE["all_consistent"] and COMPARE_OTHER["all_consistent"]
assert COMPARE_OTHER["working_directory"] == "/private/tmp"
assert COMPARE["index"]["manifest_sha256"] in MD

UNITTEST = out("unittest")
assert re.search(r"^Ran 173 tests in", UNITTEST, re.M) and "\nOK (skipped=3)" in UNITTEST
results = re.findall(r"\(([\w.]+)\.(test_\w+)\)(?:\n.*?)? \.\.\. (\w+)", UNITTEST)
assert len(results) == 173, len(results)
per_class: dict[str, list[str]] = {}
for class_name, _, status in results:
	per_class.setdefault(class_name, []).append(status)
NEW_CLASSES: dict[str, str] = {
	"contracts.test_w7_policy_contract.W7PolicySearchContractTest":
		"接到第 05 步共用验收清单：索引目录不存在 → DataAccessError；两个角色 × top_k 1/3/5/10 都满足形状约定",
	"adapters.test_w7_policy.ResultConversionTest": "字段和真实索引记录一致；分数顺序；retired 和无权的块不返回；日期未验证；unverified 只含返回片段；内部诊断不外露",
	"adapters.test_w7_policy.MappingContractTest": "W7 输出不合约定（缺字段、排名断开、回显不符、角色不对、缺未验证说明、空结果没原因）→ 报错，不悄悄修补",
	"adapters.test_w7_policy.EmptyResultAndFaultTest": "没有候选块 → 正常空结果且不加载模型；4 种坏索引、配置缺失、模型缺失、模型版本不符 → DataAccessError",
	"adapters.test_w7_policy.LifecycleTest": "同一实例查 3 次：索引 1 次、模型 1 次；创建实例时什么都不加载",
	"adapters.test_w7_loader.W7PathTest": "W7 是 W8 的同级目录；换工作目录结果不变；导入连接模块不加载 torch、不导入 W7",
	"adapters.test_w7_loader.W7ImportConflictTest": "环境里有别的 rag 包、sys.modules 里有别的 eval → 报冲突；W7 目录不存在 → 报错",
	"adapters.test_w7_loader.W7ImportReuseTest": "同一进程第二次复用；被替换的模块不会被复用；导入后 W7 目录没有新增文件；只有 w7_loader 改 sys.path",
}
test_rows: list[dict] = []
for class_name, what in NEW_CLASSES.items():
	statuses = per_class[class_name]
	assert all(status in ("ok", "skipped") for status in statuses), class_name
	test_rows.append({"name": class_name, "what": what, "count": len(statuses), "skipped": statuses.count("skipped")})
new_total = sum(row["count"] for row in test_rows)
assert new_total == 30, new_total
boundary = per_class["adapters.test_adapter_boundaries.AdapterBoundaryTest"]
test_rows.append({"name": "adapters.test_adapter_boundaries.AdapterBoundaryTest（已有，本步更新）",
	"what": "adapters 不用 import 语句导入 MCP、W7、模型或 cli；本步把 importlib、os、sys、threading、time 加进允许的标准库",
	"count": len(boundary), "skipped": 0})
old_total = 173 - new_total - len(boundary)
test_rows.append({"name": "第 03–06 步原有的其他测试", "what": "数据校验、调用约定、接口、内存 fake、JSON / SQLite；本步没有改它们", "count": old_total, "skipped": 0})

MUTATIONS = [line for line in out("mutate").splitlines() if line.strip()]
assert len(MUTATIONS) == 8 and all(line.startswith("抓到 · ") for line in MUTATIONS)
mutation_titles = [line.split(" · ", 1)[1] for line in MUTATIONS]

# ---- 课堂演示：命令必须和 README 一致 ----
OTHER_CWD = ('W8="$PWD"; (cd /tmp && "$W8/.venv/bin/python" -m carekind_w8.cli.policy_demo compare --as-of 2026-12-14 '
	'--run-dir "$W8/var/policy-compare-02")')
ROSTER = '--as-of 2026-12-14 --question "员工在哪里查看排班？" --top-k 5'
DEMOS: list[dict] = [
	{"title": "演示 1 · family 查一次", "goal": '看一次完整的真实检索：问题进去，带出处的政策片段出来。', "does": ['以家属（family）的身份问默认问题"家属探访需要提前多久预约？"。程序会建一个 W7 连接实例，它依次做这些事：导入 W7 的检索程序；读取并校验 W7 的索引 index.v2；从本机缓存加载向量模型（离线，不下载）；把问题变成向量；在 family 能看的政策块里按相关程度排序，取前 3 名。最后把每个片段按出处回到 W7 原文核对一遍再打印。只返回片段，不生成回答。'],
		"cmds": [f"{DEMO} search --role family --as-of 2026-12-14"], "outs": ["search-family"],
		"look": "每个片段的 #排名、relevance_score、出处、“原文”一行和“原文核对”、“生效日期：【未验证】”，最后的“连接实例”一行。",
		"checks": [['一共 3 个片段（#1 到 #3）', '默认 --top-k 是 3，所以最多返回 3 个'], ['真正写着"至少提前24小时"的是第 2 名 visiting@2.0:sec-02:000，不是第 1 名', 'relevance_score 只表示问题和片段在意思上有多接近，不表示这段能回答问题。第 1 名讲到场登记，也和"探访、预约"很接近。分数高不等于答案对，最后要由人读正文判断'], ['每个片段都写着"原文核对：一致"', '程序按出处里的文件和字符范围，去 W7 原文截出一段，和片段正文一字不差。说明出处是可信的，老师可以照着找到原文'], ['每个片段都是"生效日期：【未验证】"，后面 3 条【未验证】的编号正好是返回的 3 个片段', '政策原文没写生效日期，系统不能替它编一个，只能如实标出来；说明也只针对返回的片段，没有带出别的块'], ['最后一行"索引加载 1 次 · 模型加载 1 次"，本次查询要几秒，退出码 0', '第一次查询要加载模型，所以慢；这是正常的（演示 3 会看到之后变快）']],
		"if_not": '出现"原文核对：不一致"，说明索引和原文不同步；出现【故障】，先运行 doctor 看"向量模型本地缓存"一项。'},
	{"title": "演示 2 · staff 查同一个问题", "goal": '角色会影响"能在哪些政策块里找"，但不一定改变结果。', "does": ['和演示 1 完全一样，只把角色换成员工（staff）。staff 比 family 多能看一个块：staff-roster（员工排班说明）。'],
		"cmds": [f"{DEMO} search --role staff --as-of 2026-12-14"], "outs": ["search-staff"],
		"look": "和演示 1 比较片段、顺序、分数，以及【未验证】有几条。",
		"checks": [['3 个片段的编号、顺序、分数都和演示 1 完全一样', 'staff 虽然多能看 staff-roster，但它和"探访预约"关系不大，进不了前 3。角色决定"在哪些块里找"，不保证结果一定不同'], ['仍然只有 3 条【未验证】，没有提到 staff-roster', '【未验证】只写给返回的片段；没返回的块不会出现，W7 内部的候选名单不对外']],
		"if_not": '如果你的结果和演示 1 不同，先检查日期和问题是不是和网页一样；用同一份索引和模型，这一题应该和网页一致。'},
	{"title": "演示 2b · 换一个问题看角色差别", "goal": '换一个和员工排班有关的问题，就能看到角色造成的差别。', "does": ['问"员工在哪里查看排班？"，角色 staff，最多返回 5 个片段。', '同一个问题，角色换成 family。family 看不到 staff-roster，只能在探访政策里找。'],
		"cmds": [f"{DEMO} search --role staff {ROSTER}", f"{DEMO} search --role family {ROSTER}"],
		"outs": ["roster-staff", "roster-family"],
		"look": "staff-roster@1.0:sec-01:000 有没有出现；family 的分数。",
		"checks": [['staff 返回 4 个片段，staff-roster@1.0:sec-01:000 排第 3（0.3996），正文"员工通过内部排班系统查看个人排班安排"才是这题的答案', 'staff 能看员工排班政策。这又一次说明：排第 1 的不一定是答案'], ['family 返回 3 个片段，里面没有 staff-roster', 'family 看不到员工专用的政策。这个筛选是 W7 做的，W8 没有重做'], ['虽然写了 --top-k 5，staff 只返回 4 个，family 只返回 3 个', '索引里一共 5 个块，其中探访政策 1.0 版已作废，不参加检索；staff 能看的有效块只有 4 个，family 只有 3 个。top-k 只是上限'], ['family 的 3 个片段都回答不了"员工在哪里查看排班"（最高分 0.4763），但还是返回了', 'W7 没有分数门槛，本步也不加。"有返回"不等于"找到了答案"，要由人或后面的步骤判断']],
		"if_not": '如果 family 的结果里出现 staff-roster，说明角色筛选出了问题，要停下来查。'},
	{"title": "演示 3 · 同一个连接实例连续查询", "goal": '同一个连接实例只加载一次索引和模型，之后反复使用。', "does": ['在一个程序里只建一个连接实例，用同一个问题连续查 4 次，角色在 family、staff 之间轮流。每查一次就打印这个实例到目前为止加载过几次索引和模型、查了几次、这次花了多少秒。'],
		"cmds": [f"{DEMO} repeat --as-of 2026-12-14 --times 4"], "outs": ["repeat"],
		"look": "每次的“连接实例”一行：加载次数、已查询次数、本次查询耗时。",
		"checks": [['4 次查询后都显示"索引加载 1 次 · 模型加载 1 次"，"已查询"从 1 增加到 4', '同一个连接实例只准备一次，之后都复用。如果每次都重新加载，加载次数会变成 2、3、4'], ['第 1 次"本次查询"约 2 秒，第 2–4 次约 0.006 秒', '第一次的时间主要花在导入 torch 和加载模型上，真正检索很快。秒数随机器不同，看前后的量级差别就行'], ['每次的第 1 名都是 visiting@2.0:sec-03:001（family、staff 轮流）', '这一题两个角色结果相同，和演示 1、2 一致']],
		"if_not": '如果加载次数随查询次数增加，说明复用失效：每次查询都要多等几秒。'},
	{"title": "演示 4 · W7 原始入口和 W8 连接模块对照", "goal": 'W8 只是转了一手，没有改变 W7 的检索结果。', "does": ['family 和 staff 各查两遍：第一遍直接调用 W7 自己的 load_index() 和 retrieve()（不经过 W8）；第二遍经过 W8 连接模块。然后逐项比较命中、顺序、分数（容差 1e-6）、正文和出处，把完整记录（索引哈希、模型版本、参数、耗时）写进 var/policy-compare-01/compare.json。下面第二段输出是在同一个目录再运行一次：目录里已经有记录，程序拒绝覆盖。'],
		"cmds": [f"{DEMO} compare --as-of 2026-12-14 --run-dir var/policy-compare-01"],
		"outs": ["compare", "compare-again"],
		"look": "family、staff 两行的“一致”、“最大分数差”和顺序；完整记录 var/policy-compare-01/compare.json。第二段是同一目录再运行一次。",
		"checks": [['family、staff 两行都是"一致"', 'W7 自己查出来的结果，和经过 W8 转换后的结果，在片段、顺序、正文、出处上逐项相同'], ['最大分数差 0.0e+00', '分数没有变化（允许 0.000001 的误差）：W8 没有重新计算或改动分数'], ['顺序是 sec-03 > sec-02 > sec-04，和演示 1 一致；退出码 0', '有任何差异时会多打印"差异：……"行，退出码变成 1'], ['第二段：同一个 --run-dir 再运行，提示"运行目录已有文件，停止以免覆盖"，退出码 2', '不会覆盖上一次的记录。要重复演示，换一个新目录名，例如 var/policy-compare-03']],
		"if_not": '打开 compare.json 能看到索引哈希、模型版本、参数和耗时，这就是本次对照的记录。'},
	{"title": "演示 5 · 换一个工作目录启动", "goal": 'W8 靠代码文件的位置找到 W7，和你在哪个目录运行命令无关。', "does": ['先用 W8="$PWD" 记住 W8 目录；括号里切到 /tmp，用绝对路径调用 W8 的 Python 运行同样的对照，记录写回 W8 的 var/policy-compare-02。括号结束后终端回到原来的目录。'],
		"cmds": [OTHER_CWD], "outs": ["compare-other-cwd"],
		"look": "结果是否和演示 4 相同；compare.json 里的 working_directory。",
		"checks": [['两行仍然是"一致"、分数差 0，和演示 4 一样', '从别的目录启动，W8 仍然找到了同一份 W7 和索引'], ['记录写在 <W8>/var/policy-compare-02/compare.json（网页把本机路径换成了 <W8>），文件里 "working_directory": "/private/tmp"', '程序确实是在 /tmp 里运行的（macOS 上 /tmp 的真实路径是 /private/tmp）。W7 的位置从代码文件推算，和当前目录无关']],
		"if_not": '如果提示找不到 W7 或导入失败，说明路径推算依赖了当前目录，这是错误。'},
	{"title": "演示 6 · 坏索引是故障，不是空结果", "goal": '索引坏了要明确报错，不能假装"没有找到相关政策"。', "does": ['把 W7 的索引复制到 var/policy-fault-01/broken-index，改掉其中 vectors.jsonl 的一个数字，让它和 manifest 里记的哈希对不上，再用这份坏索引查一次。W7 的 load_index 发现文件不一致后报错，连接模块把错误转成 DataAccessError。W7 的原索引不动。'],
		"cmds": [f"{DEMO} fault --as-of 2026-12-14 --run-dir var/policy-fault-01"], "outs": ["fault"],
		"look": "【故障】一行和最后的退出码。", "checks": [['第一行：已复制索引到 var/policy-fault-01/broken-index，并改动了一个数字（W7 原索引没有改动）', '只改副本，W7 的文件不动'], ['【故障】DataAccessError：加载 W7 索引：索引缺失、损坏或与向量化配置不一致（RetrievalError）', 'W7 校验索引时发现文件和记录的哈希对不上，拒绝使用；W8 把它报成统一的数据访问故障，括号里是 W7 原来的错误类型'], ['没有出现"空结果"，也没有任何片段', '坏索引不能当成"没找到相关政策"，否则用户会以为政策里没有这条规定'], ['退出码 0', '这个演示就是要让故障出现，故障按预期出现就算演示成功']],
		"if_not": '如果坏索引没有报错，命令会打印"没有报错：这不符合预期"，并以退出码 1 结束。'},
]
for name, needles in (("search-family", ["原文核对：一致", "#2  relevance_score=0.6896  visiting@2.0:sec-02:000"]),
		("roster-staff", ["#3  relevance_score=0.3996  staff-roster@1.0:sec-01:000", "#4 "]),
		("compare-again", ["运行目录已有文件", "[退出码 2]"]), ("fault", ["没有改动", "RetrievalError", "[退出码 0]"]),
		("compare-other-cwd", ["<W8>/var/policy-compare-02/compare.json"])):
	assert all(needle in out(name) for needle in needles), name
assert "staff-roster" not in out("roster-family") and "#4 " not in out("roster-family")
for demo in DEMOS:
	assert len(demo["does"]) == len(demo["cmds"]), demo["title"]
	demo["outs"] = [out(name) for name in demo["outs"]]
	demo["label"], demo["label_kind"] = ("故障", "fault") if "fault" in demo["cmds"][0] else ("实际检索结果", "real")
TEST_DEMO = {"title": "最后 · 运行本步测试和全部测试", "goal": '普通测试能证明转换和故障处理是对的，但它们不是真实检索的证据。', "does": ['只运行本步新增的 3 个测试模块，共 30 项；-v 会逐项列出测试名字和结果。', '运行 tests/ 下的全部测试，共 173 项，用来检查前六步有没有被改坏。这两条命令都不加载真实向量模型，问题向量化用的是测试替身。'],
	"cmds": [RUN_TESTS, ALL_TESTS], "label": "测试替身", "label_kind": "double",
	"outs": ["\n".join(UNITTEST.splitlines()[-4:])],
	"look": "最后的 Ran … 和 OK (skipped=3)；-v 输出里 3 个 skipped 的原因。",
	"checks": [['第一条命令最后是 Ran 30 tests 和 OK (skipped=3)', '本步新增的 30 项里 27 项通过，3 项按设计跳过'], ['-v 输出里跳过的 3 项，原因是"需要预先放入片段（fake 的能力）；W7 连接模块读真实索引，不能预置数据"', '这 3 项只适用于内存 fake，所以跳过，不算失败'], ['第二条命令最后是 Ran 173 tests 和 OK (skipped=3)（下面的输出就是这一条）', '前六步的测试和本步的一起通过，没有回归；跳过的是同一批 3 项'], ['几秒内跑完，不会加载模型', '测试用测试替身，证明的是转换和故障处理；真实检索的证据是演示 4']],
		"if_not": '看到 FAILED 或 ERROR 说明有回归，按列出的测试名去查。'}
check_readme([CD, RUN_TESTS, ALL_TESTS] + [cmd for demo in DEMOS for cmd in demo["cmds"]])

# ---- §3 准备好的结果 vs 真实检索 ----
def hit_line(hit: object) -> str:
	return f"#{hit.rank}  relevance_score={hit.relevance_score:.4f}  {hit.source.chunk_id}  「{hit.source.section_title}」\n    {hit.text}"


FAKE_OUT = "\n".join(hit_line(hit) for hit in seed.FAMILY_VISITING_HITS)
IMPL = {
	"fake": {"title": "准备好的结果：PreparedPolicySearch（第 05 步，只在测试里）", "label": "历史记录", "label_kind": "history",
		"out_title": " seed.py 里事先写好的 3 个片段", "out": FAKE_OUT,
		"note": f"这些片段和分数抄自 W7 {seed.POLICY_AS_OF.isoformat()} 的运行记录；fake 只是原样交回，as_of 只回显，问题换一个字就查不到。",
		"flow": [
			["same", "调用 search(SearchPolicyInput(question, as_of, top_k), \"family\")"],
			["diff", "片段从哪来：测试代码里写好的 (policy_role, question) → 片段 对照表"],
			["diff", "怎么找：按角色和问题原文查表；不筛选、不向量化、不排序"],
			["diff", "出故障：测试传 unavailable=True，故意报 DataAccessError"],
			["same", "按 top_k 截断；没有就返回空 hits + no_match_reason"],
			["same", "返回 PolicySearchResult：排名、分数、正文、出处、未验证说明、相关性说明"]]},
	"real": {"title": "真实检索：W7PolicySearch（本步）", "label": "实际检索结果", "label_kind": "real",
		"out_title": " 演示 1 的实际输出（family，as_of 2026-12-14）", "out": out("search-family"),
		"note": "分数和第 05 步抄下来的历史记录取整后相同，但这是 2026-12-14 用本机模型重新算出来的，不是同一次运行。",
		"flow": [
			["same", "调用 search(SearchPolicyInput(question, as_of, top_k), \"family\")"],
			["diff", "片段从哪来：W7 的 artifacts/index.v2（5 个块和它们的向量），先经 W7 校验哈希、模型版本、维度和编码配置"],
			["diff", "怎么找：W7 按角色、status、生效日期筛选 → 用本机缓存的向量模型给问题编码 → 余弦相似度排序"],
			["diff", "出故障：索引坏、模型缺失、导入冲突 → DataAccessError（真实故障，不是开关）"],
			["same", "按 top_k 截断；没有候选块时返回空 hits + no_match_reason"],
			["same", "返回 PolicySearchResult：排名、分数、正文、出处、未验证说明、相关性说明"]]},
}

# ---- §4 一次检索 ----
def role_view(role: str) -> dict:
	raw = RAW["raw"][role]
	decisions = {item["chunk_id"]: {"keep": item["decision"] == "keep", "why": "；".join(item["excluded_by"])} for item in raw["filtering"]}
	matches = {item["chunk_id"]: {"rank": item["rank"], "score": item["score"]} for item in raw["matches"]}
	return {"decisions": decisions, "matches": matches, "kept": raw["counts"]["after_filter"], "returned": raw["counts"]["returned"]}


model = RAW["raw"]["family"]["index"]
WALK = {
	"chunks": [{key: chunk[key] for key in ("chunk_id", "allowed_roles", "status", "effective_date")} for chunk in RAW["chunks"]],
	"roles": {role: role_view(role) for role in ("family", "staff")},
	"vector_text": (f"“{seed.POLICY_QUESTION}” → 384 个数字组成的向量（L2 归一化）。模型 {model['model_id']} @ {model['model_revision'][:12]}，"
		f"本机缓存、离线加载。这次给问题编码用了 {RAW['raw']['family']['timings_seconds']['query_embedding']} 秒。"
		"索引里每一块的向量是 W7 建索引时用同一个模型、同样方式算好的。"),
	"steps": [
		{"title": "① 索引里一共 5 块", "mode": "none", "column": "判定",
			"text": "W7 的 index.v2 有 5 个块，每块带可读角色、status 和 effective_date（5 块都没有声明）。还没开始筛选。"},
		{"title": "② 按角色、status、生效日期筛选（W7 filter_decision）", "mode": "filter", "column": "判定",
			"text": "每一块检查三件事：角色 {role} 在可读角色里、status 是 current、已声明的生效日期不晚于 as_of。没声明日期的块照常通过，但记为“未验证”。{role} 保留 {kept} 块。筛选不看问题文字。"},
		{"title": "③ 把问题变成向量（W7 Embedder.encode_queries）", "mode": "filter", "column": "判定", "vector": True,
			"text": "只有筛选后还有块，W7 才给问题编码；如果一块都不剩，直接返回空结果，连模型都不加载。"},
		{"title": "④ 和每个保留块比相似度，取前 3（W7 rank_chunks）", "mode": "rank", "column": "排名 · 分数",
			"text": "向量都已归一化，点积就是余弦相似度。分数高的排前面，同分按 chunk_id 排，取前 top_k = 3 个，返回 {returned} 块。"},
		{"title": "⑤ 连接模块换成 W8 的 PolicySearchResult", "mode": "convert", "column": "W8 结果里",
			"text": "返回的块变成 hits，带排名、分数、正文、出处和“未验证”说明；没返回的块（包括筛掉的）在 W8 结果里一个字都不出现。"},
	],
}

# ---- §5 转换 ----
def raw_excerpt(role: str) -> str:
	raw = dict(RAW["raw"][role])
	raw["matches"] = [raw["matches"][0], f"…另外 {len(raw['matches']) - 1} 条，字段相同"]
	raw["filtering"] = [{key: item[key] for key in ("chunk_id", "decision", "excluded_by")} for item in raw["filtering"]]
	return json.dumps(raw, ensure_ascii=False, indent=2)


def w8_excerpt(role: str) -> str:
	result = dict(RAW["w8"][role])
	result["hits"] = [result["hits"][0], f"…另外 {len(result['hits']) - 1} 条，字段相同"]
	return json.dumps(result, ensure_ascii=False, indent=2)


def convert_view(role: str) -> dict:
	raw = RAW["raw"][role]
	returned = {item["chunk_id"] for item in raw["matches"]}
	hidden = [note.split("：", 1)[0] for note in raw["unverified"] if note.split("：", 1)[0] not in returned]
	excluded = [item["chunk_id"] for item in raw["filtering"] if item["decision"] == "exclude"]
	w8 = RAW["w8"][role]
	assert len(w8["unverified"]) == len(raw["unverified"]) - len(hidden)
	return {
		"w7": raw_excerpt(role), "w8": w8_excerpt(role),
		"w7_notes": [
			f"filtering：{len(raw['filtering'])} 条，含被排除块的编号和原因（{', '.join(excluded)}）→ 不对外",
			f"counts：筛选前 {raw['counts']['before_filter']} / 筛选后 {raw['counts']['after_filter']} / 返回 {raw['counts']['returned']} → 不对外",
			f"unverified：{len(raw['unverified'])} 条" + (f"，其中 {', '.join(hidden)} 没有返回" if hidden else "，都对应返回的块"),
			"timings_seconds、notes、question → 不对外",
		],
		"w8_notes": [
			f"hits：{len(w8['hits'])} 条，字段按第 04 步约定改名（version → document_version，出处收进 source）",
			f"unverified：{len(w8['unverified'])} 条，只对应返回的块" + ("（没返回的块编号被去掉）" if hidden else ""),
			"index：索引路径、清单哈希、模型 ID 和版本，原样保留",
			"relevance_note：每次都随结果返回，提醒分数不是正确率",
		],
	}


CONV_ROWS = [
	["matches[].rank / score / text", "hits[].rank / relevance_score / text", "原样保留，分数不取整"],
	["document_id, version, section_id, section_title, chunk_id, path, start_char, end_char", "hits[].source（PolicySourceRef）", "原样保留；version 改名 document_version"],
	["effective_date", "effective_date + effective_date_verified", "null → None + False（未验证），不推断日期"],
	["index.path / manifest_sha256 / model_id / model_revision", "index（PolicyIndexRef）", "原样保留；路径相对 W7 目录"],
	["empty_reason", "no_match_reason", "只在没有片段时有值；用 W8 的统一写法（和内存 fake 相同）"],
	["unverified", "unverified", "只为返回片段生成（W8 统一写法）；W7 的列表只用来核对"],
	["filtering / counts / timings_seconds / notes / question", "—", "不对外：会透露被排除的块和筛掉的数量"],
]

LIFECYCLE = [
	"W7 在哪：w7_loader.py 用自己的 __file__ 往上数 3 层是 W8 目录，W7 是它的同级目录 w7-policy-rag/；和终端当前目录无关（演示 5）。",
	"导入前：sys.modules 里已有的 rag / eval 必须来自 W7；还没导入的，用 importlib.util.find_spec 确认环境里没有别的同名包。",
	"导入时：把 W7 目录放到 sys.path 最前面，临时打开 sys.dont_write_bytecode，所以不会在 W7 写 .pyc。",
	"导入后：所有 rag.* / eval.* 模块都必须来自 W7；同一进程第二次调用直接复用，但每次都重新核对。",
	"索引：第一次查询时用 W7 的 load_index() 读取并校验（哈希、chunk_id 对应、维度、归一化、模型版本、编码配置），之后同一实例复用。",
	"模型：W7 真正要给问题编码时才加载；加载前打开离线模式（HF_HUB_OFFLINE=1），只用本机缓存，不下载；之后同一实例复用；加载失败不缓存。",
	"只导入 W8 模块、创建 W7PolicySearch、收集普通测试：都不导入 torch、不加载模型（有子进程测试）。",
]

# ---- §6 原文 ----
corpus_path = W7 / "corpus" / "visiting-current.md"
CORPUS = corpus_path.read_text(encoding="utf-8")
source_hits = []
for match in RAW["raw"]["family"]["matches"]:
	assert match["path"] == "corpus/visiting-current.md"
	source_hits.append({"rank": match["rank"], "chunk_id": match["chunk_id"], "start": match["start_char"], "end": match["end_char"],
		"document": f"{match['document_id']} v{match['version']} · {match['section_id']}「{match['section_title']}」",
		"same": CORPUS[match["start_char"]:match["end_char"]] == match["text"]})
assert all(hit["same"] for hit in source_hits)

# ---- §7 三个误解 ----
roster_staff = out("roster-staff")
assert "staff-roster@1.0:sec-01:000" in roster_staff and "staff-roster" not in out("roster-family")
MIS = {
	"date": [
		"index.v2 的 5 个块都没有声明 effective_date。",
		"W7 的做法：照常参与检索（按 status=current 和权限），但写一条“无法确认在 as_of 是否已生效”。",
		"W8 保留成 effective_date=None、effective_date_verified=False，演示输出标【未验证】。",
		"不能把它说成“已生效”；也不能自己推断日期。",
	],
	"score": [
		"relevance_score 是问题和片段向量的余弦相似度，只表示语义相关程度。",
		"不是正确率，也不是“答案可信度”。例：真正回答“提前多久”的“至少提前24小时”只排第 2（0.6896），第 1 名讲的是到场登记。",
		"W7 没有分数门槛：family 问“员工在哪里查看排班？”，照样返回 3 个探访片段（最高 0.4763）。本步没有改变这一点。",
		"每次结果都带 relevance_note，提醒调用方。",
	],
	"empty": [
		"空结果是正常结果：这个角色在这个日期没有任何可读、current、已生效的块。hits 为空，no_match_reason 写原因，不加载模型。",
		"用真实 index.v2 演示不出空结果（两个角色都有候选块），所以由测试用临时索引副本证明（只留 staff 专用的那一块，用 family 查）。",
		"故障一律抛 DataAccessError：索引缺失或被改动、模型版本 / 维度 / 编码配置不一致、配置缺失、模型缺失、导入冲突。",
		"不能用空结果掩盖故障；后续 service 会把 DataAccessError 转成 DEPENDENCY_UNAVAILABLE。",
	],
	"roster_out": roster_staff + "\n\n" + out("roster-family"),
	"fault_out": out("fault") + "\n\n" + out("model-missing"),
}

# ---- §8 对照表 ----
def verdict(item: dict) -> str:
	return f"{item['verdict']}：片段、顺序、正文、出处、日期都相同；最大分数差 {item['max_score_difference']:.1e}（容差 {COMPARE['parameters']['score_tolerance']}）"


family_item, staff_item = COMPARE["comparisons"]
assert (family_item["policy_role"], staff_item["policy_role"]) == ("family", "staff")
w7_first = family_item["w7_direct"]["seconds_total_with_fresh_model_load"]
bridge_first = family_item["w8_bridge"]["seconds"]
bridge_second = staff_item["w8_bridge"]["seconds"]
COMPARE_ROWS = [
	["参数", f"问题“{COMPARE['parameters']['question']}”，as_of {COMPARE['parameters']['as_of']}，top_k {COMPARE['parameters']['top_k']}，角色 family、staff"],
	["索引", f"{COMPARE['index']['path']}，manifest_sha256 {COMPARE['index']['manifest_sha256']}"],
	["模型", f"{COMPARE['index']['model_id']} @ {COMPARE['index']['model_revision']}（本机缓存，离线模式）"],
	["环境", f"Python {COMPARE['environment']['python']}，{COMPARE['environment']['platform']}，"
		+ "，".join(f"{name} {version}" for name, version in COMPARE["environment"]["libraries"].items())],
	["family", verdict(family_item)],
	["staff", verdict(staff_item) + f"；W7 原始 unverified {staff_item['w7_direct']['unverified_count_all_candidates']} 条（含未返回块），W8 {len(staff_item['w8_bridge']['unverified'])} 条"],
	["换工作目录", f"从 {COMPARE_OTHER['working_directory']} 启动：family、staff 都是“一致”"],
	["同一运行目录再运行", "拒绝，退出码 2，不覆盖"],
	["坏索引（fault）", "DataAccessError：加载 W7 索引…（RetrievalError），W7 原索引没有改动"],
	["模型缺失（HF_HOME 指向空目录）", "DataAccessError：加载向量模型：模型缺失或加载失败（OSError），退出码 1；空目录里 0 个文件（没有下载）"],
	["耗时（只作参考）", f"W7 原始入口第一次 {w7_first} 秒（含第一次导入 torch 和加载模型）；连接模块在同一进程第一次 {bridge_first} 秒"
		f"（torch 已导入，含加载自己的模型）、第二次 {bridge_second} 秒（复用）。另见演示 3。"],
	["没有做", "没有重复运行会调用生成式模型的 W7 问答评测；对照记录只写在 W8 的 var/，不写进 W7"],
]

SNAPSHOT = (f"真实检索对照：family、staff 两个角色的 W7 原始入口和 W8 连接模块结果完全一致（最大分数差 0）。"
	f"173 项自动检查通过（3 项按设计跳过），其中 30 项是本步新增；普通单测不加载真实模型。故意改坏连接模块 8 处，8 处都被测试抓到。"
	"下面的输出来自同一次运行；本机路径已换成 <W8>。")

PAGE = {
	"snapshot": SNAPSHOT,
	"browser_note": "浏览器检查：本页只在 Chromium（Playwright，1920 / 1280 / 1024 / 375 宽）里检查过链接、按钮、步进、复制和文件图；Safari、Firefox、投屏和打印效果没有看。",
	"words": [
		["连接模块", "bridge / adapter", "转接头：两边插头形状不同，中间接一个，电还是原来的电。", "W7PolicySearch：W8 的 PolicySearchPort ↔ W7 的 retrieve()。"],
		["索引", "index", "图书馆的卡片柜：每本书一张卡，卡上有位置和摘要。", "W7 的 artifacts/index.v2：5 个块的正文、出处和向量，加一份带哈希的清单。"],
		["向量化", "embedding", "把一句话换成地图上的坐标，意思相近的句子坐标也相近。", "问题和每个块都变成 384 个数字；模型 paraphrase-multilingual-MiniLM-L12-v2。"],
		["相关性分数", "relevance score", "两个坐标有多近，不代表那本书写得对。", "余弦相似度，例如 0.6951；不是正确率，W7 也没有门槛。"],
		["未验证", "unverified", "药盒上没印有效期：能用，但说不准过没过期。", "原文没声明 effective_date 的片段，照常返回，但标明“无法确认在 as_of 是否已生效”。"],
		["空结果 / 故障", "empty / DataAccessError", "“书架上没有这类书” vs “图书馆停电了”。", "没有可读的块 → 空 hits + 原因；索引坏、模型缺失 → DataAccessError。"],
		["测试替身", "test double", "演习用的假火警：能练流程，但不能证明真的着火时会怎样。", "VectorEchoEmbedder：普通单测里代替模型，只证明调用和转换。"],
	],
	"impl": IMPL,
	"walk": WALK,
	"code": {
		"filter": source_lines(W7 / "rag" / "retrieve.py", "def filter_decision(", "\n\ndef validate_top_k"),
		"convert": mapping_tail(),
		"search": source_lines(W8 / "src/carekind_w8/adapters/w7_policy.py", "\tdef search(self, query", "\n\n\tdef _prepare"),
		"loader": source_lines(W8 / "src/carekind_w8/adapters/w7_loader.py", "def import_w7(", "\n\n\ndef load_w7_modules"),
	},
	"convert": {role: convert_view(role) for role in ("family", "staff")},
	"conv_rows": CONV_ROWS,
	"lifecycle": LIFECYCLE,
	"source": {"corpus": CORPUS, "hits": source_hits,
		"path_display": "<W7>/corpus/visiting-current.md（<W7> = 06-app-development/engineering/w7-policy-rag）",
		"note": "文件开头的 --- 之间是 front matter（document_id、version、status、allowed_roles 等），片段出处里的文档和版本就来自这里。"
			"policy_demo search 会自动做同样的核对，每个片段打印“原文核对：一致”。2026-12-14 对索引里全部 5 个块核对过，都一致。"},
	"mis": MIS,
	"compare_rows": COMPARE_ROWS,
	"test_rows": test_rows,
	"skip_text": ("跳过的 3 项：第 05 步 PolicySearchContract 的前三题要求“预先放入片段”，那是内存 fake 的能力。W7 连接模块读的是真实索引，不能预置数据，"
		"所以明确跳过（-v 输出写明原因），没有为了通过而把真实检索换成固定答案。适用的故障约定和形状约定照常运行。"),
	"mutations": mutation_titles,
	"demos": DEMOS + [TEST_DEMO],
	"demo_cd": CD,
	"demo_parts": [
		["cd 06-app-development/engineering/w8-data-service-mcp", "从仓库根目录进入 W8 目录。后面的命令都在这里运行"],
		[".venv/bin/python", "用 W8 自己的虚拟环境里的 Python 3.12（第 02 步装好了向量模型需要的库）；不要换成系统自带的 python"],
		["-m carekind_w8.cli.policy_demo", "运行演示程序 src/carekind_w8/cli/policy_demo.py"],
		["search", "子命令：用一个角色查一次，打印片段、排名、分数和出处"],
		["repeat", "子命令：同一个连接实例连续查几次，看索引和模型是否只加载一次"],
		["compare", "子命令：同一问题分别走 W7 原始入口和 W8 连接模块，逐项比较，记录写进 --run-dir"],
		["fault", "子命令：复制一份索引并改坏，再查一次，看故障怎样报出来"],
		["--role family / --role staff", "以哪个政策角色检索，决定能在哪些政策块里找（staff-roster 只有 staff 能看）。这是教学输入，不是登录，也不是权限检查（第 08 步才做）"],
		["--as-of 2026-12-14", "检索日期：W7 按这个日期判断哪个版本有效。写死日期是为了和网页里的快照对得上；不写就用今天"],
		["--question \"…\"", "要查的问题；不写就用\"家属探访需要提前多久预约？\""],
		["--top-k 5", "最多返回几个片段，默认 3。是\"最多\"不是\"至少\"；W7 没有分数门槛，不相关的片段也可能进来"],
		["--times 4", "repeat 一共查几次，默认 3"],
		["--run-dir var/…", "记录写到哪个目录。必须是新目录或空目录，已有文件就拒绝（退出码 2），也不能在 W7 里。重复演示请换一个新名字"],
	],
	"done": ["W7PolicySearch：实现 PolicySearchPort.search，复用 W7 的筛选、向量化、排序和索引校验", "结果转换：去掉内部诊断，只保留返回片段的未验证说明",
		"空结果和故障分开；故障一律 DataAccessError", "W7 导入管理：路径不依赖当前目录、查同名冲突、不写 .pyc、同进程复用",
		"索引和模型在同一实例里复用；只导入模块不加载模型", "四个课堂演示和 W7 / W8 真实对照"],
	"unverified": ["只在 macOS arm64 + Python 3.12.12 上运行过；其他平台的分数可能有极小差别", "只用一个主问题做了 W7 / W8 对照；另一个问题只做了演示",
		"多线程同时第一次查询时的模型加载只有锁保护，没有专门的并发测试", "本页只在 Chromium 里检查过"],
	"limits": ["policy_role 由调用方传入；本步不做认证、不做权限策略", "W7 没有分数门槛：不相关的问题也会返回片段",
		"index.v2 的块都没有 effective_date，“已生效 / 尚未生效”只在转换测试里覆盖", "问题超过模型 128 个 token 时 W7 报错，连接模块报 DataAccessError（W8 允许 200 个字符）",
		"打开离线模式会改本进程的 HF_HUB_OFFLINE、TRANSFORMERS_OFFLINE", "W7 目录会留在本进程 sys.path 的最前面"],
	"later": ["权限策略：由可信身份算出 policy_role 和数据范围（第 08 步）", "业务 service：searchPolicy 用例、审计、错误映射（第 09–10 步）",
		"MCP server 和终端（第 13–15 步）", "最终自然语言回答（本课不做）"],
	"files": [
		["src/carekind_w8/adapters/w7_loader.py", "找到 W7、检查同名冲突、导入 W7 模块且不写 .pyc、同进程复用", "被 w7_policy.py、policy_demo.py 使用"],
		["src/carekind_w8/adapters/w7_policy.py", "W7PolicySearch：调用 W7 load_index() / retrieve()，管理索引和模型生命周期，故障 → DataAccessError", "实现 ports/interfaces.py 的 PolicySearchPort"],
		["src/carekind_w8/adapters/w7_policy_mapping.py", "W7 结果 dict → PolicySearchResult；去掉内部诊断，只保留返回片段的说明", "使用 domain/models.py 的类型"],
		["src/carekind_w8/cli/policy_demo.py", "课堂演示：search / repeat / compare / fault", "调用 w7_policy.py、policy_compare.py"],
		["src/carekind_w8/cli/policy_compare.py", "W7 原始入口 vs W8 连接模块逐字段对照", "被 policy_demo compare 调用"],
		["tests/adapters/w7_support.py", "临时索引副本、测试替身 VectorEchoEmbedder、CountingFactory", "被两个专项测试和契约接入使用"],
		["tests/adapters/test_w7_policy.py", "连接模块专项 15 项", "w7_support.py"],
		["tests/adapters/test_w7_loader.py", "路径和导入 10 项（冲突在子进程里制造）", "w7_loader.py"],
		["tests/contracts/test_w7_policy_contract.py", "接到第 05 步共用验收清单（2 项运行，3 项按设计跳过）", "read_contracts.py"],
		["docs/w7-policy-bridge.md", "本步完整说明（本页的内容来源）", "本页"],
		["docs/7 w7-policy-bridge.html", "本页", "—"],
		["docs/page-build/", "本页的取数、生成和浏览器检查脚本（capture7.sh、capture_raw7.py、mutate7.py、build7.py、check7.py 等）", "var/page7-capture/"],
		["src/carekind_w8/cli/doctor.py（修改）", "只改“尚未验证”清单的文字", "—"],
		["tests/adapters/test_adapter_boundaries.py（修改）", "允许的标准库加上 importlib、os、sys、threading、time", "—"],
	],
}
for path, *_ in PAGE["files"]:
	first = path.split("（")[0]
	assert first == "docs/7 w7-policy-bridge.html" or (W8 / first).exists(), path
for name in re.findall(r"`(test_\w+)`", MD):
	assert any(test == name for _, test, _ in results) or (W8 / "tests" / "adapters" / f"{name}.py").exists() \
		or (W8 / "tests" / "contracts" / f"{name}.py").exists(), f"文档提到的测试不存在：{name}"

style = re.search(r"<style>\n(.*?)</style>", PAGE6, re.S).group(1)
assert ".fm-board" in style and ".s6-chain" in style
html = TEMPLATE.replace("__STYLE__\n", style)
html = html.replace("__TIME__", TIME)
html = html.replace("__DATA__", json.dumps(PAGE, ensure_ascii=False).replace("</", "<\\/"))
html = html.replace("__SPEC__", json.dumps(STEP7, ensure_ascii=False, indent=1).replace("</", "<\\/"))
html = html.replace("__PAGE_JS__", (HERE / "page7.js").read_text(encoding="utf-8"))
html = html.replace("__FILEMAP_JS__", (HERE / "filemap.js").read_text(encoding="utf-8"))
leftover = re.findall(r"__[A-Z_]+__", html)
assert not leftover, leftover
assert "/Users/" not in html
target = W8 / "docs" / "7 w7-policy-bridge.html"
target.write_text(html, encoding="utf-8")
print(target.name, len(html.splitlines()), "lines")
