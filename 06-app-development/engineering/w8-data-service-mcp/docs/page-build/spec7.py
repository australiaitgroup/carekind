"""第 07 步页面的"本步文件图"数据（#filemap-spec）。路径相对 docs/；说法来自文件开头的说明、W8 README 和 w7-policy-bridge.md。"""

DOC_NOTE: str = "老师和学员"
RUN_SEARCH: str = ".venv/bin/python -m carekind_w8.cli.policy_demo search --role family --as-of 2026-12-14"
RUN_COMPARE: str = ".venv/bin/python -m carekind_w8.cli.policy_demo compare --as-of 2026-12-14 --run-dir var/policy-compare-01"
RUN_TESTS: str = (
	".venv/bin/python -m unittest tests.contracts.test_w7_policy_contract tests.adapters.test_w7_policy "
	"tests.adapters.test_w7_loader -v"
)

OLD_NODES: list[dict] = [
	{"key": "ports", "name": "interfaces.py、models.py（第 04–05 步）", "sub": "PolicySearchPort 和结果格式", "kind": "old",
		"path": "src/carekind_w8/ports/interfaces.py、src/carekind_w8/domain/models.py",
		"role": "政策检索接口 PolicySearchPort 和 SearchPolicyInput、PolicyHit、PolicySearchResult。本步一个字都没改；连接模块照着它们写。",
		"who": "w7_policy.py、w7_policy_mapping.py", "href": "../src/carekind_w8/ports/interfaces.py", "href_text": "打开 interfaces.py"},
	{"key": "w7", "name": "W7：rag/retrieve.py、embed.py、index.v2", "sub": "W7 的检索程序和索引（只读）", "kind": "old",
		"path": "../w7-policy-rag/rag/、../w7-policy-rag/artifacts/index.v2/",
		"role": "真正做筛选、问题向量化、排序和索引校验的代码，以及 5 个块的索引。本步只读复用，没有修改，也没有在里面写 .pyc 或运行记录。",
		"who": "w7_loader.py 导入，w7_policy.py 调用", "href": "../../w7-policy-rag/rag/retrieve.py", "href_text": "打开 W7 retrieve.py"},
	{"key": "contracts", "name": "read_contracts.py（第 05 步）", "sub": "共用验收清单", "kind": "old",
		"path": "tests/contracts/read_contracts.py",
		"role": "PolicySearchContract 和 assert_policy_result_invariants。本步不复制、不修改，只给连接模块接上工厂。",
		"who": "test_w7_policy_contract.py", "href": "../tests/contracts/read_contracts.py", "href_text": "打开 read_contracts.py"},
]

BRIDGE_NODES: list[dict] = [
	{"key": "loader", "name": "w7_loader.py", "sub": "找到 W7、安全导入", "kind": "new", "path": "src/carekind_w8/adapters/w7_loader.py",
		"role": "从自己的 __file__ 推算 W7 目录；导入前查同名 rag / eval 包，导入时不写 .pyc，导入后核对模块都来自 W7；同一进程复用。整个 W8 只有它改 sys.path。",
		"who": "w7_policy.py、policy_demo.py", "href": "../src/carekind_w8/adapters/w7_loader.py"},
	{"key": "bridge", "name": "w7_policy.py", "sub": "W7PolicySearch", "kind": "new", "path": "src/carekind_w8/adapters/w7_policy.py",
		"role": "PolicySearchPort 的 W7 实现：调用 W7 load_index() 和 retrieve()；索引和模型在第一次用到时才加载、之后复用；模型只从本机缓存离线加载；故障报 DataAccessError。",
		"who": "policy_demo.py、测试", "href": "../src/carekind_w8/adapters/w7_policy.py"},
	{"key": "mapping", "name": "w7_policy_mapping.py", "sub": "W7 结果 → W8 格式", "kind": "new", "path": "src/carekind_w8/adapters/w7_policy_mapping.py",
		"role": "把 W7 的结果 dict 换成 PolicySearchResult：保留排名、分数、正文、出处、索引和模型标识；去掉 filtering、counts、timings；只保留返回片段的未验证说明；W7 输出不合约定就报错。",
		"who": "w7_policy.py", "href": "../src/carekind_w8/adapters/w7_policy_mapping.py"},
	{"key": "adocs", "name": "adapters/ 的 README、CLAUDE、__init__（修改）", "sub": "目录说明", "kind": "mod",
		"path": "src/carekind_w8/adapters/README.md、CLAUDE.md、__init__.py",
		"role": "加上第 07 步的三个文件、导入规则和关键函数。", "who": DOC_NOTE, "href": "../src/carekind_w8/adapters/README.md"},
]

DEMO_NODES: list[dict] = [
	{"key": "demo", "name": "policy_demo.py", "sub": "课堂演示入口", "kind": "new", "path": "src/carekind_w8/cli/policy_demo.py",
		"role": "search、repeat、compare、fault 四个子命令。--role 是教学输入，不代表认证已实现。输出用【实际检索结果】【未验证】【故障】区分。",
		"who": "老师", "run": RUN_SEARCH, "href": "../src/carekind_w8/cli/policy_demo.py"},
	{"key": "compare", "name": "policy_compare.py", "sub": "W7 原始入口 vs W8", "kind": "new", "path": "src/carekind_w8/cli/policy_compare.py",
		"role": "同一组参数先直接调用 W7 的 load_index() + retrieve()，再经连接模块调用；逐字段比较，分数容差 1e-6；记录索引哈希、模型版本、环境和耗时。",
		"who": "policy_demo.py compare", "run": RUN_COMPARE, "href": "../src/carekind_w8/cli/policy_compare.py"},
	{"key": "var", "name": "var/policy-compare-01/ 等", "sub": "演示时才生成", "kind": "local",
		"path": "var/policy-compare-01/compare.json、var/policy-fault-01/broken-index/",
		"role": "compare 的对照记录和 fault 改坏的索引副本，只在你的电脑上（var/ 已被 .gitignore 忽略），不写进 W7。课程维护人取数后已移走，老师从空目录开始。",
		"who": "老师"},
	{"key": "doctor", "name": "doctor.py（修改）", "sub": "\"尚未验证\"清单", "kind": "mod", "path": "src/carekind_w8/cli/doctor.py",
		"role": "只改了\"尚未验证\"清单的文字：doctor 自己仍不加载模型、不检索；真实检索对照要单独运行 policy_demo compare。",
		"who": "老师", "href": "../src/carekind_w8/cli/doctor.py"},
]

TEST_NODES: list[dict] = [
	{"key": "tcontract", "name": "test_w7_policy_contract.py", "sub": "接上共用验收清单", "kind": "new",
		"path": "tests/contracts/test_w7_policy_contract.py",
		"role": "把连接模块接到 PolicySearchContract：故障约定和形状约定照常运行；只适用于 fake 的 3 项\"预先放入片段\"明确跳过并写明原因。",
		"who": DOC_NOTE, "run": RUN_TESTS, "href": "../tests/contracts/test_w7_policy_contract.py"},
	{"key": "support", "name": "tests/adapters/w7_support.py", "sub": "测试替身和临时索引", "kind": "new", "path": "tests/adapters/w7_support.py",
		"role": "在临时目录复制、裁剪或改坏 index.v2；VectorEchoEmbedder 是测试替身（不是模型），只能证明调用和转换，不能当作真实检索证据。",
		"who": "两个专项测试文件", "href": "../tests/adapters/w7_support.py"},
	{"key": "tpolicy", "name": "test_w7_policy.py", "sub": "连接模块专项 15 项", "kind": "new", "path": "tests/adapters/test_w7_policy.py",
		"role": "字段和真实索引记录一致、日期未验证、unverified 只含返回片段、内部诊断不外露、正常空结果、坏索引、模型缺失、索引和模型复用。",
		"who": DOC_NOTE, "href": "../tests/adapters/test_w7_policy.py"},
	{"key": "tloader", "name": "test_w7_loader.py", "sub": "路径和导入 10 项", "kind": "new", "path": "tests/adapters/test_w7_loader.py",
		"role": "W7 路径、换工作目录、导入时不加载模型、同名包冲突、同进程复用、W7 目录没有新增文件。",
		"who": DOC_NOTE, "href": "../tests/adapters/test_w7_loader.py"},
]

DOC_NODES: list[dict] = [
	{"key": "md", "name": "w7-policy-bridge.md", "sub": "本步的完整说明", "kind": "new", "path": "docs/w7-policy-bridge.md",
		"role": "本页的内容来源：调用关系、字段对应、原文核对方法、三个容易误解的地方、测试和真实对照、限制。", "who": DOC_NOTE,
		"href": "w7-policy-bridge.md"},
	{"key": "html", "name": "7 w7-policy-bridge.html", "sub": "本页：阅读版", "kind": "new", "path": "docs/7 w7-policy-bridge.html",
		"role": "阅读版。输出是一次实际运行的静态快照；浏览器不会加载模型。", "who": DOC_NOTE},
	{"key": "build", "name": "docs/page-build/", "sub": "网页生成脚本", "kind": "new", "path": "docs/page-build/",
		"role": "capture7.sh 按 README 运行演示取数，build7.py 生成本页，check7.py 用浏览器检查。代码或索引改了要重新运行。", "who": "课程维护人",
		"href": "page-build/README.md"},
	{"key": "policy", "name": "权限策略", "sub": "第 08 步", "kind": "later", "path": "第 08 步",
		"role": "由可信身份算出 policy_role 和数据范围。本步没有提前写；演示里的角色是命令参数。", "who": "—"},
]

STEP7: dict = {
	"where": {"before": "在 ", "after": " 里，这一步是右侧“谁实际读写？”那一列中间的“07 接入 W7 政策检索”格子。图片里的进度图例还停在第 05 步。"},
	"columns": [
		{"arrow": True, "groups": [{"t": "已有的（本步只读）", "nodes": OLD_NODES}]},
		{"arrow": True, "groups": [{"t": "W7 连接模块（正式代码）", "nodes": BRIDGE_NODES}]},
		{"arrow": True, "groups": [{"t": "课堂演示", "nodes": DEMO_NODES}]},
		{"groups": [{"t": "谁来验收？", "nodes": TEST_NODES}, {"t": "说明写在哪？", "nodes": DOC_NODES}]},
	],
	"routes": [
		{"label": "看全部", "desc": "从左往右：已有的接口和 W7 → 本步的连接模块 → 课堂演示 → 验收和说明。蓝色虚线框是后续步骤才有的。"},
		{"label": "一次政策查询", "order": ["demo", "bridge", "loader", "w7", "mapping", "ports"],
			"desc": "policy_demo.py search → W7PolicySearch → w7_loader 导入 W7 → W7 筛选、向量化、排序 → w7_policy_mapping 换成 PolicySearchResult（本页 §4、§5）。"},
		{"label": "W7 和 W8 对照", "order": ["compare", "w7", "bridge", "var"],
			"desc": "policy_compare.py 先直接调用 W7，再经连接模块调用，逐字段比较，记录写进 var/ 下的 compare.json（本页 §8）。"},
		{"label": "同一张验收清单", "order": ["contracts", "tcontract", "support", "bridge"],
			"desc": "第 05 步的验收题不改不复制；test_w7_policy_contract.py 只写工厂，问题向量化换成测试替身（本页 §8）。"},
		{"label": "制造故障", "order": ["support", "tpolicy", "tloader", "bridge"],
			"desc": "w7_support.py 在临时目录改坏索引副本；test_w7_policy.py 检查报 DataAccessError 而不是空结果；test_w7_loader.py 在子进程里放一个假的 rag 包检查冲突。"},
	],
}
