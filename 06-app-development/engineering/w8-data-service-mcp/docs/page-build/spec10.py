"""第 10 步页面的"本步文件图"数据（#filemap-spec）。路径相对 docs/；说法来自文件开头的说明、W8 README 和 create-draft-service.md。"""

DOC_NOTE: str = "老师和学员"
DEMO: str = ".venv/bin/python -m carekind_w8.cli.draft_demo"
RUN_CREATE: str = (f"{DEMO} create --principal STAFF-A1 --run-dir var/draft-demo-01 --request "
	"'{\"resident_id\": \"RES-A01\", \"task_id\": \"TASK-A01\", \"transcript_id\": \"TR-A01\", "
	"\"expected_transcript_version\": 1, \"idempotency_key\": \"idem-A1-TR-A01-0001\"}'")
RUN_SHOW: str = f"{DEMO} show --run-dir var/draft-demo-01"
RUN_TESTS: str = ".venv/bin/python -m unittest discover -s tests/drafts -t . -v"

DATA_NODES: list[dict] = [
	{"key": "json", "name": "json_fixtures.py（第 06 步）", "sub": "住户、任务、转录的固定快照", "kind": "old",
		"path": "src/carekind_w8/adapters/json_fixtures.py",
		"role": "JsonResidentRepository、JsonTaskRepository、JsonTranscriptRepository 和身份共用一个 JsonFixtureStore：来自同一份快照。本步没改。",
		"who": "wiring.py 创建", "href": "../src/carekind_w8/adapters/json_fixtures.py", "href_text": "打开 json_fixtures.py"},
	{"key": "sqlite", "name": "sqlite_store.py（第 06 步）", "sub": "四类记录一个事务", "kind": "old",
		"path": "src/carekind_w8/adapters/sqlite_store.py",
		"role": "SqliteDraftStore：unit of work 在一个 BEGIN IMMEDIATE 里写 Draft、版本、防重复提交记录、成功审计；主键冲突 → IdempotencyKeyTaken。本步没改。",
		"who": "wiring.py 打开", "href": "../src/carekind_w8/adapters/sqlite_store.py", "href_text": "打开 sqlite_store.py"},
	{"key": "clock", "name": "system_clock.py（第 09 步）", "sub": "本机时间", "kind": "old",
		"path": "src/carekind_w8/adapters/system_clock.py",
		"role": "created_at 和审计时间都来自同一个 Clock；测试用固定时钟。本步没改。",
		"who": "wiring.py", "href": "../src/carekind_w8/adapters/system_clock.py"},
]

RULE_NODES: list[dict] = [
	{"key": "domain", "name": "domain/models.py（第 04 步）", "sub": "输入解析、指纹、结果类型", "kind": "old",
		"path": "src/carekind_w8/domain/models.py",
		"role": "parse_create_progress_note_draft_input（拒绝 role、confirmed 等字段和布尔版本号）、request_fingerprint、ProgressNoteDraftCreated。本步没改。",
		"who": "create_draft.py", "href": "../src/carekind_w8/domain/models.py"},
	{"key": "checks", "name": "access/（第 08 步）", "sub": "角色、范围、来源检查", "kind": "old",
		"path": "src/carekind_w8/access/permissions.py、source_checks.py",
		"role": "data_scope_for（family → ACCESS_DENIED）、check_draft_sources（可见 → 关联 → 版本 → 已确认）。本步没改，直接复用。",
		"who": "create_draft.py", "href": "../src/carekind_w8/access/README.md"},
	{"key": "audit", "name": "access/audit.py（修改）", "sub": "新增重放审计", "kind": "mod",
		"path": "src/carekind_w8/access/audit.py",
		"role": "新增 REPLAY_MARK 和 record_draft_replay：重放写一行带 idempotent-replay 标记的 allowed；写不进去 → DEPENDENCY_UNAVAILABLE。其余（reject、abandon_draft_and_reject、draft_success_event）是第 08 步的。",
		"who": "create_draft.py", "href": "../src/carekind_w8/access/audit.py"},
]

SERVICE_NODES: list[dict] = [
	{"key": "service", "name": "services/create_draft.py", "sub": "createProgressNoteDraft", "kind": "new",
		"path": "src/carekind_w8/services/create_draft.py",
		"role": "输入与角色 → 防重复提交判断 → 读来源并检查 → 生成正文 → 四类记录一起提交；处理重放、冲突和提交时的 key 竞争。",
		"who": "wiring.py 组装", "href": "../src/carekind_w8/services/create_draft.py"},
	{"key": "body", "name": "services/draft_body.py", "sub": "固定模板正文", "kind": "new",
		"path": "src/carekind_w8/services/draft_body.py",
		"role": "render_draft_body：来源 ID、确认记录、原文 SHA-256、逐字照录的原文。不调用模型，不写任务标题或住户资料。",
		"who": "create_draft.py", "href": "../src/carekind_w8/services/draft_body.py"},
	{"key": "respond", "name": "services/responses.py（第 09 步）", "sub": "响应包装", "kind": "old",
		"path": "src/carekind_w8/services/responses.py",
		"role": "respond：成功 → success_response，ContractError → error_response。本步没改。",
		"who": "draft_demo.py", "href": "../src/carekind_w8/services/responses.py"},
]

ENTRY_NODES: list[dict] = [
	{"key": "wiring", "name": "wiring.py（修改）", "sub": "新增 build_draft_session", "kind": "mod", "path": "src/carekind_w8/wiring.py",
		"role": "build_draft_session：受控入口的 principal_id → 可信身份；创建 JSON repository 和 SqliteDraftStore 注入 CreateDraftService。不创建 W7。",
		"who": "draft_demo.py、集成测试", "href": "../src/carekind_w8/wiring.py"},
	{"key": "demo", "name": "cli/draft_demo.py", "sub": "课堂演示", "kind": "new", "path": "src/carekind_w8/cli/draft_demo.py",
		"role": "create、show（只读取证视图，不是业务接口）、fault；打印身份、请求、响应、draft_id / is_replay、四类记录数的变化、审计行和数据库的绝对路径。",
		"who": "老师", "run": RUN_CREATE, "href": "../src/carekind_w8/cli/draft_demo.py"},
	{"key": "var", "name": "var/draft-demo-01/ 等", "sub": "演示时才生成", "kind": "local",
		"path": "var/draft-demo-01/drafts.sqlite3",
		"role": "演示的数据库（以及两个故障库），只在你的电脑上（var/ 已被 .gitignore 忽略）。课程维护人取数后已移进 var/page10-capture/run-dirs/。",
		"who": "老师", "run": RUN_SHOW},
	{"key": "later", "name": "MCP server", "sub": "后续步骤", "kind": "later", "path": "后续步骤",
		"role": "把四个 service 通过 MCP 暴露成工具。本步没有提前写；人工审核、确认、发布不在本课程这里做。", "who": "—"},
]

TEST_NODES: list[dict] = [
	{"key": "tsupport", "name": "tests/drafts/support.py、sqlite_race.py", "sub": "组装和竞争设施", "kind": "new",
		"path": "tests/drafts/support.py、tests/drafts/sqlite_race.py",
		"role": "内存实现 + 固定时钟组装 service；HookedStore 在查完 key 之后插入另一次提交；真实 SQLite 的线程 / 进程竞争。",
		"who": "本步测试", "href": "../tests/drafts/support.py"},
	{"key": "tests", "name": "tests/drafts/test_*.py", "sub": "本步测试", "kind": "new", "path": "tests/drafts/",
		"role": "最小场景、防重复提交、来源检查、正文、故障、真实 JSON + SQLite 集成和竞争。",
		"who": DOC_NOTE, "run": RUN_TESTS, "href": "../tests/drafts/README.md"},
]

DOC_NODES: list[dict] = [
	{"key": "md", "name": "create-draft-service.md", "sub": "本步的完整说明", "kind": "new", "path": "docs/create-draft-service.md",
		"role": "本页的内容来源：分工、调用链、三组概念、重放和冲突、提交和撤销、代码、演示、测试。", "who": DOC_NOTE,
		"href": "create-draft-service.md"},
	{"key": "html", "name": "10 create-draft-service.html", "sub": "本页：阅读版", "kind": "new", "path": "docs/10 create-draft-service.html",
		"role": "阅读版。输出是一次实际运行的静态快照；浏览器不能运行 Python。", "who": DOC_NOTE},
	{"key": "build", "name": "docs/page-build/*10*", "sub": "网页生成脚本", "kind": "new", "path": "docs/page-build/",
		"role": "capture10.sh 按 README 运行演示和测试取数，build10.py 生成本页，check10.py 用浏览器检查。代码改了要重新运行。",
		"who": "课程维护人", "href": "page-build/README.md"},
]

STEP10: dict = {
	"where": {"before": "在 ", "after": " 里，这一步是第一个会写数据的 service：还没有 MCP。图片里的进度图例可能还停在更早的步骤，以本页为准。"},
	"columns": [
		{"arrow": True, "groups": [{"t": "取数据和保存（第 06、09 步）", "nodes": DATA_NODES}]},
		{"arrow": True, "groups": [{"t": "规则和约定（第 04、08 步）", "nodes": RULE_NODES}]},
		{"arrow": True, "groups": [{"t": "创建 Draft service（正式代码）", "nodes": SERVICE_NODES}]},
		{"arrow": True, "groups": [{"t": "组装入口和课堂演示", "nodes": ENTRY_NODES}]},
		{"groups": [{"t": "谁来验收？", "nodes": TEST_NODES}, {"t": "说明写在哪？", "nodes": DOC_NODES}]},
	],
	"routes": [
		{"label": "看全部", "desc": "从左往右：取数据和保存 → 规则 → service → 组装入口和演示 → 验收和说明。蓝色虚线框是后续步骤才有的。"},
		{"label": "一次首次创建", "order": ["demo", "wiring", "domain", "checks", "json", "service", "body", "sqlite", "clock", "audit", "respond", "var"],
			"desc": "draft_demo create → wiring 建立身份并注入 → 解析输入、检查角色 → 查 key（没有）→ 读住户、任务、转录并检查 → 生成正文 → 四类记录一起提交 → respond（本页 §3、§6）。"},
		{"label": "一次重放", "order": ["demo", "wiring", "domain", "service", "sqlite", "audit", "respond", "var"],
			"desc": "查到同一个 key、指纹相同 → 不读来源、不写业务记录 → 写一行带重放标记的 allowed → 返回第一次的结果，is_replay=true（本页 §5）。"},
		{"label": "service 依赖什么", "order": ["service", "body", "domain", "checks", "audit"],
			"desc": "service 只导入标准库、domain、ports、access；具体实现只在 wiring.py 里创建（本页 §7）。"},
		{"label": "验收", "order": ["tsupport", "tests", "service", "body", "wiring", "sqlite"],
			"desc": "单元测试用内存实现和固定时钟；集成测试经 wiring 读真实 JSON、写临时 SQLite，含两个连接和两个进程的竞争（本页 §8）。"},
	],
}
