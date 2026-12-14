"""第 09 步页面的"本步文件图"数据（#filemap-spec）。路径相对 docs/；说法来自文件开头的说明、W8 README 和 read-services.md。"""

DOC_NOTE: str = "老师和学员"
DEMO: str = ".venv/bin/python -m carekind_w8.cli.direct_demo"
RUN_A01: str = (f"{DEMO} call --principal STAFF-A1 --use-case getResidentContext --request '{{\"resident_id\": \"RES-A01\"}}' "
	"--run-dir var/direct-demo-01")
RUN_TESTS: str = ".venv/bin/python -m unittest discover -s tests/services -t . -v"

DATA_NODES: list[dict] = [
	{"key": "json", "name": "json_fixtures.py（第 06 步）", "sub": "读 fixtures 的固定快照", "kind": "old",
		"path": "src/carekind_w8/adapters/json_fixtures.py",
		"role": "JsonPersonnelSource、JsonResidentRepository、JsonTaskRepository 共用一个 JsonFixtureStore：身份和住户、任务来自同一份快照。本步没改。",
		"who": "wiring.py 创建", "href": "../src/carekind_w8/adapters/json_fixtures.py", "href_text": "打开 json_fixtures.py"},
	{"key": "w7", "name": "w7_policy.py（第 07 步）", "sub": "W7 政策检索连接模块", "kind": "old",
		"path": "src/carekind_w8/adapters/w7_policy.py",
		"role": "W7PolicySearch：第一次搜政策时才读索引、离线加载向量模型。本步没改。",
		"who": "wiring.py 创建", "href": "../src/carekind_w8/adapters/w7_policy.py", "href_text": "打开 w7_policy.py"},
	{"key": "sqlite", "name": "sqlite_store.py（第 06 步）", "sub": "审计写进 SQLite", "kind": "old",
		"path": "src/carekind_w8/adapters/sqlite_store.py",
		"role": "SqliteDraftStore 实现 AuditPort：审计写进 audit_events 表。本步没改；只读 service 不写 Draft、版本或幂等记录。",
		"who": "wiring.py 打开", "href": "../src/carekind_w8/adapters/sqlite_store.py", "href_text": "打开 sqlite_store.py"},
	{"key": "clock", "name": "adapters/system_clock.py", "sub": "本机时间", "kind": "new",
		"path": "src/carekind_w8/adapters/system_clock.py",
		"role": "SystemClock：带时区、去掉微秒的本机时间，给审计用。测试用固定时钟。",
		"who": "wiring.py", "href": "../src/carekind_w8/adapters/system_clock.py"},
]

RULE_NODES: list[dict] = [
	{"key": "access", "name": "access/（第 08 步）", "sub": "身份、权限、政策角色", "kind": "old",
		"path": "src/carekind_w8/access/identity.py、permissions.py",
		"role": "build_trusted_identity、data_scope_for、require_visible、policy_role_of。本步没改，service 直接复用。",
		"who": "三个 service", "href": "../src/carekind_w8/access/README.md"},
	{"key": "audit", "name": "access/audit.py（修改）", "sub": "新增 run_audited", "kind": "mod",
		"path": "src/carekind_w8/access/audit.py",
		"role": "新增 run_audited：输入校验也放进审计边界，审计 ID 边执行边记。run_audited_read 改成它的包装，行为不变（第 08 步的 60 项测试仍通过）。",
		"who": "三个 service", "href": "../src/carekind_w8/access/audit.py"},
	{"key": "domain", "name": "domain/models.py（第 04 步）", "sub": "parse_*_input、响应格式", "kind": "old",
		"path": "src/carekind_w8/domain/models.py",
		"role": "三个用例的输入校验和结果类型、success_response / error_response。本步没改。",
		"who": "三个 service、responses.py", "href": "../src/carekind_w8/domain/models.py"},
]

SERVICE_NODES: list[dict] = [
	{"key": "resident", "name": "services/resident_context.py", "sub": "getResidentContext", "kind": "new",
		"path": "src/carekind_w8/services/resident_context.py",
		"role": "校验 → 角色和范围 → 取住户 → 可见 → 只取 4 个字段 → 审计 → 返回。",
		"who": "wiring.py 组装", "href": "../src/carekind_w8/services/resident_context.py"},
	{"key": "tasks", "name": "services/shift_tasks.py", "sub": "getShiftTasks", "kind": "new",
		"path": "src/carekind_w8/services/shift_tasks.py",
		"role": "先确认班次可见，再取本人的任务；没有任务是成功的空列表；repository 交来别人的任务当作故障。",
		"who": "wiring.py 组装", "href": "../src/carekind_w8/services/shift_tasks.py"},
	{"key": "policy", "name": "services/policy_search.py", "sub": "searchPolicy", "kind": "new",
		"path": "src/carekind_w8/services/policy_search.py",
		"role": "角色只来自 policy_role_of；空结果成功；检索故障 → DEPENDENCY_UNAVAILABLE；审计只记 chunk_id。不生成回答。",
		"who": "wiring.py 组装", "href": "../src/carekind_w8/services/policy_search.py"},
	{"key": "respond", "name": "services/responses.py", "sub": "响应包装", "kind": "new",
		"path": "src/carekind_w8/services/responses.py",
		"role": "respond：成功 → success_response，ContractError → error_response；其他异常照常抛出。",
		"who": "direct_demo.py", "href": "../src/carekind_w8/services/responses.py"},
]

ENTRY_NODES: list[dict] = [
	{"key": "wiring", "name": "wiring.py", "sub": "组装入口", "kind": "new", "path": "src/carekind_w8/wiring.py",
		"role": "唯一创建具体 JSON、SQLite、W7 对象的地方：open_audit_store、build_read_session（受控入口的 principal_id → 可信身份 + 三个 service）。",
		"who": "direct_demo.py、集成测试", "href": "../src/carekind_w8/wiring.py"},
	{"key": "demo", "name": "cli/direct_demo.py", "sub": "课堂演示：直接调用", "kind": "new", "path": "src/carekind_w8/cli/direct_demo.py",
		"role": "call、dependency-fault、audit-fault 三个子命令；打印身份、请求、对外响应、request_id、审计行和审计库的绝对路径。",
		"who": "老师", "run": RUN_A01, "href": "../src/carekind_w8/cli/direct_demo.py"},
	{"key": "var", "name": "var/direct-demo-01/ 等", "sub": "演示时才生成", "kind": "local",
		"path": "var/direct-demo-01/direct-audit.sqlite3",
		"role": "演示的审计库（以及故障演示的索引副本和故障库），只在你的电脑上（var/ 已被 .gitignore 忽略）。课程维护人取数后已移走。",
		"who": "老师", "run": RUN_A01},
	{"key": "later", "name": "创建 Draft service · MCP", "sub": "第 10 步及以后", "kind": "later", "path": "第 10 步及以后",
		"role": "创建待审核 Draft 的 service 和 MCP server。本步没有提前写。", "who": "—"},
]

TEST_NODES: list[dict] = [
	{"key": "tsupport", "name": "tests/services/support.py", "sub": "内存实现组装", "kind": "new", "path": "tests/services/support.py",
		"role": "用内存 repository、准备好的检索结果和固定时钟组装三个 service；记录传给检索的角色。",
		"who": "本步测试", "href": "../tests/services/support.py"},
	{"key": "tests", "name": "tests/services/test_*.py", "sub": "本步测试", "kind": "new", "path": "tests/services/",
		"role": "最小场景、三个 service 的完整场景、共同要求、依赖边界、真实 JSON + SQLite 集成；真实 W7 冒烟测试默认跳过。",
		"who": DOC_NOTE, "run": RUN_TESTS, "href": "../tests/services/README.md"},
]

DOC_NODES: list[dict] = [
	{"key": "md", "name": "read-services.md", "sub": "本步的完整说明", "kind": "new", "path": "docs/read-services.md",
		"role": "本页的内容来源：分工、调用链、三个 service 的对照表、代码、演示、测试。", "who": DOC_NOTE,
		"href": "read-services.md"},
	{"key": "html", "name": "9 read-services.html", "sub": "本页：阅读版", "kind": "new", "path": "docs/9 read-services.html",
		"role": "阅读版。输出是一次实际运行的静态快照；浏览器不能运行 Python。", "who": DOC_NOTE},
	{"key": "build", "name": "docs/page-build/*9*", "sub": "网页生成脚本", "kind": "new", "path": "docs/page-build/",
		"role": "capture9.sh 按 README 运行演示和测试取数，build9.py 生成本页，check9.py 用浏览器检查。代码改了要重新运行。",
		"who": "课程维护人", "href": "page-build/README.md"},
]

STEP9: dict = {
	"where": {"before": "在 ", "after": " 里，这一步是把数据、规则组织成 service 的那一格：还没有 MCP。图片里的进度图例可能还停在更早的步骤，以本页为准。"},
	"columns": [
		{"arrow": True, "groups": [{"t": "取数据和审计（第 06、07 步 + 时钟）", "nodes": DATA_NODES}]},
		{"arrow": True, "groups": [{"t": "规则和约定（第 04、08 步）", "nodes": RULE_NODES}]},
		{"arrow": True, "groups": [{"t": "三个只读 service（正式代码）", "nodes": SERVICE_NODES}]},
		{"arrow": True, "groups": [{"t": "组装入口和课堂演示", "nodes": ENTRY_NODES}]},
		{"groups": [{"t": "谁来验收？", "nodes": TEST_NODES}, {"t": "说明写在哪？", "nodes": DOC_NODES}]},
	],
	"routes": [
		{"label": "看全部", "desc": "从左往右：取数据 → 规则 → service → 组装入口和演示 → 验收和说明。蓝色虚线框是后续步骤才有的。"},
		{"label": "一次读住户", "order": ["demo", "wiring", "json", "resident", "access", "audit", "sqlite", "respond", "var"],
			"desc": "direct_demo call → wiring 建立身份、创建 JSON / SQLite 实现并注入 → resident_context 校验、授权、取数、整理 → audit 写进 SQLite → respond 包成响应（本页 §2、§4）。"},
		{"label": "一次搜政策", "order": ["demo", "wiring", "w7", "policy", "access", "audit", "sqlite", "respond"],
			"desc": "角色只由 policy_role_of 决定 → W7PolicySearch 离线检索 → 审计只记返回片段的 chunk_id（本页 §4）。"},
		{"label": "service 依赖什么", "order": ["resident", "tasks", "policy", "access", "audit", "domain"],
			"desc": "service 只导入 domain、ports、access；具体实现只在 wiring.py 里创建（本页 §3）。"},
		{"label": "验收", "order": ["tsupport", "tests", "resident", "tasks", "policy", "wiring"],
			"desc": "单元测试用内存实现和固定时钟；集成测试经 wiring 读真实 JSON、写临时 SQLite；真实 W7 冒烟测试单独运行（本页 §5）。"},
	],
}
