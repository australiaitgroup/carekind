"""第 08 步页面的"本步文件图"数据（#filemap-spec）。路径相对 docs/；说法来自文件开头的说明、W8 README 和 permission-matrix.md。"""

DOC_NOTE: str = "老师和学员"
DEMO: str = ".venv/bin/python -m carekind_w8.cli.access_demo"
RUN_IDENTITY: str = f"{DEMO} identity --principal STAFF-A1"
RUN_CHECK: str = f"{DEMO} check --principal STAFF-A1 --id RES-A01 --run-dir var/access-demo-01"
RUN_TESTS: str = ".venv/bin/python -m unittest discover -s tests/access -t . -v"

OLD_NODES: list[dict] = [
	{"key": "fixtures", "name": "principals.json、shifts.json、residents.json", "sub": "第 03 步合成数据（只读）", "kind": "old",
		"path": "fixtures/principals.json、fixtures/shifts.json、fixtures/residents.json",
		"role": "人员的角色、机构、班次（principals），班次里每位员工分到哪些住户（shifts 的 assignments），住户属于哪个机构。本步一个字都没改。",
		"who": "json_fixtures.py 读取", "href": "../fixtures/principals.json", "href_text": "打开 principals.json"},
	{"key": "domain", "name": "domain/models.py、errors.py（第 04 步）", "sub": "Principal、policy_role_for、错误代码", "kind": "old",
		"path": "src/carekind_w8/domain/models.py、src/carekind_w8/domain/errors.py",
		"role": "Principal / Scope 的形状、policy_role_for、ContractError 和 7 个错误代码。本步没改，access/ 直接复用。",
		"who": "access/ 全部模块", "href": "../src/carekind_w8/domain/models.py", "href_text": "打开 models.py"},
	{"key": "sqlite", "name": "sqlite_store.py（第 06 步）", "sub": "AuditPort、DraftUnitOfWork 的真实实现", "kind": "old",
		"path": "src/carekind_w8/adapters/sqlite_store.py",
		"role": "审计写进 audit_events 表；成功审计和 Draft 在同一个事务里。本步没改，演示和集成测试用它。",
		"who": "access_demo.py、test_audit.py", "href": "../src/carekind_w8/adapters/sqlite_store.py", "href_text": "打开 sqlite_store.py"},
]

READ_NODES: list[dict] = [
	{"key": "ports", "name": "ports/records.py、interfaces.py（修改）", "sub": "PersonnelFacts、PersonnelSource", "kind": "mod",
		"path": "src/carekind_w8/ports/records.py、src/carekind_w8/ports/interfaces.py",
		"role": "新增 PrincipalRecord、ShiftAssignmentRecord、PersonnelFacts 三个记录类型和 PersonnelSource 接口。规则只依赖这些类型，不知道数据存在 JSON 里。",
		"who": "identity.py、json_fixtures.py", "href": "../src/carekind_w8/ports/records.py"},
	{"key": "json", "name": "json_parsing.py、json_fixtures.py（修改）", "sub": "固定快照多读人员和分配", "kind": "mod",
		"path": "src/carekind_w8/adapters/json_parsing.py、src/carekind_w8/adapters/json_fixtures.py",
		"role": "第 06 步的固定快照现在多读 principals.json 和 shifts.json 的 assignments（snapshot_id 变为 cfd3be3b4a628c66）；JsonPersonnelSource 交出 PersonnelFacts。文件读取只在这里。",
		"who": "access_demo.py、test_identity.py", "href": "../src/carekind_w8/adapters/json_fixtures.py"},
]

RULE_NODES: list[dict] = [
	{"key": "identity", "name": "access/identity.py", "sub": "principal_id → 可信身份 + 范围", "kind": "new",
		"path": "src/carekind_w8/access/identity.py",
		"role": "build_trusted_identity：核对 principals 和 shifts 两边互相对应，算出 Principal 和 AccessScope；任何一处对不上都入口失败，不给默认权限。",
		"who": "permissions.py、audit.py、access_demo.py", "href": "../src/carekind_w8/access/identity.py"},
	{"key": "perm", "name": "access/permissions.py", "sub": "权限矩阵和两层判断", "kind": "new",
		"path": "src/carekind_w8/access/permissions.py",
		"role": "ROLE_PERMISSIONS；第一层 require_role_allows / data_scope_for（ACCESS_DENIED）；第二层 require_visible（RESOURCE_UNAVAILABLE）；policy_role_of。",
		"who": "source_checks.py、audit.py", "href": "../src/carekind_w8/access/permissions.py"},
	{"key": "source", "name": "access/source_checks.py", "sub": "创建 Draft 前的来源检查", "kind": "new",
		"path": "src/carekind_w8/access/source_checks.py",
		"role": "三种转录状态；check_draft_sources：可见性 → 关联 → 版本 → 确认。纯函数，不生成正文、不写数据。",
		"who": "第 10 步 service、access_demo.py", "href": "../src/carekind_w8/access/source_checks.py"},
	{"key": "audit", "name": "access/audit.py", "sub": "统一审计规则", "kind": "new",
		"path": "src/carekind_w8/access/audit.py",
		"role": "AuditRecorder、run_audited_read（读取前判断 → 审计 → 返回）、abandon_draft_and_reject（先回滚草稿事务再写拒绝审计）；审计失败时的对外 / 内部错误。",
		"who": "第 09、10 步 service、access_demo.py", "href": "../src/carekind_w8/access/audit.py"},
]

DEMO_NODES: list[dict] = [
	{"key": "demo", "name": "cli/access_demo.py", "sub": "课堂演示入口", "kind": "new", "path": "src/carekind_w8/cli/access_demo.py",
		"role": "identity、check、policy-role、audit-fault、transcripts 五个子命令。--principal 是受控入口；输出都标【权限检查演示】或【规则检查演示】，不是业务功能。",
		"who": "老师", "run": RUN_IDENTITY, "href": "../src/carekind_w8/cli/access_demo.py"},
	{"key": "var", "name": "var/access-demo-01/ 等", "sub": "演示时才生成", "kind": "local",
		"path": "var/access-demo-01/access-audit.sqlite3、var/access-fault-01/audit-fault.sqlite3",
		"role": "check 的审计库和 audit-fault 的故障库，只在你的电脑上（var/ 已被 .gitignore 忽略）。课程维护人取数后已移走，老师从空目录开始。",
		"who": "老师", "run": RUN_CHECK},
	{"key": "svc", "name": "三个只读 service · 创建 Draft service", "sub": "第 09、10 步", "kind": "later", "path": "第 09–10 步",
		"role": "会调用本步的 run_audited_read、check_draft_sources 和审计规则。本步没有提前写。", "who": "—"},
]

TEST_NODES: list[dict] = [
	{"key": "tsupport", "name": "tests/access/support.py", "sub": "人员种子、固定时钟", "kind": "new", "path": "tests/access/support.py",
		"role": "从 fixtures 抄写的人员和班次分配（test_identity 会和真实 JSON 逐项核对）、构造的 TASK-X-A01、固定时钟、内存仓库。",
		"who": "本步 5 个测试文件", "href": "../tests/access/support.py"},
	{"key": "tests", "name": "tests/access/test_*.py", "sub": "本步 60 项", "kind": "new", "path": "tests/access/",
		"role": "身份 18、权限 13、来源检查 12、审计 15（含真实 SQLite 5 项）、依赖边界 2。",
		"who": DOC_NOTE, "run": RUN_TESTS, "href": "../tests/access/README.md"},
	{"key": "tadapters", "name": "tests/adapters/support.py（修改）", "sub": "临时 fixtures 带人员", "kind": "mod", "path": "tests/adapters/support.py",
		"role": "write_fixture_directory 也写 principals.json 和 shifts.json 的 assignments，第 06 步的测试不受影响。",
		"who": "tests/adapters/", "href": "../tests/adapters/support.py"},
]

DOC_NODES: list[dict] = [
	{"key": "md", "name": "permission-matrix.md", "sub": "本步的完整说明", "kind": "new", "path": "docs/permission-matrix.md",
		"role": "本页的内容来源：定义、矩阵、两层判断、来源检查、审计规则、测试、已完成和后续。", "who": DOC_NOTE,
		"href": "permission-matrix.md"},
	{"key": "html", "name": "8 permission-matrix.html", "sub": "本页：阅读版", "kind": "new", "path": "docs/8 permission-matrix.html",
		"role": "阅读版。输出是一次实际运行的静态快照；浏览器不能运行 Python。", "who": DOC_NOTE},
	{"key": "build", "name": "docs/page-build/*8*", "sub": "网页生成脚本", "kind": "new", "path": "docs/page-build/",
		"role": "capture8.sh 按 README 运行演示取数，build8.py 生成本页，check8.py 用浏览器检查。代码改了要重新运行。", "who": "课程维护人",
		"href": "page-build/README.md"},
]

STEP8: dict = {
	"where": {"before": "在 ", "after": " 里，这一步是“谁可以看什么？”那一格：在 service 之前，先算出身份和范围。图片里的进度图例可能还停在更早的步骤，以本页为准。"},
	"columns": [
		{"arrow": True, "groups": [{"t": "已有的（本步只读）", "nodes": OLD_NODES}]},
		{"arrow": True, "groups": [{"t": "读取人员资料（修改）", "nodes": READ_NODES}]},
		{"arrow": True, "groups": [{"t": "共用规则 access/（正式代码）", "nodes": RULE_NODES}]},
		{"arrow": True, "groups": [{"t": "课堂演示", "nodes": DEMO_NODES}]},
		{"groups": [{"t": "谁来验收？", "nodes": TEST_NODES}, {"t": "说明写在哪？", "nodes": DOC_NODES}]},
	],
	"routes": [
		{"label": "看全部", "desc": "从左往右：已有的数据和约定 → 读取人员资料 → 共用规则 → 课堂演示 → 验收和说明。蓝色虚线框是后续步骤才有的。"},
		{"label": "算出身份和范围", "order": ["fixtures", "json", "ports", "identity", "demo"],
			"desc": "principals.json + shifts.json → json_fixtures.py 的固定快照 → PersonnelFacts → identity.py 算出 Principal 和 AccessScope → access_demo identity 打印（本页 §2）。"},
		{"label": "一次读取的判断和审计", "order": ["demo", "identity", "perm", "audit", "sqlite", "var"],
			"desc": "access_demo check → 角色（ACCESS_DENIED）→ 范围和对象（RESOURCE_UNAVAILABLE）→ 审计写进 SQLite → var/ 下的审计库（本页 §3、§5）。"},
		{"label": "创建 Draft 前的检查", "order": ["source", "perm", "domain", "svc"],
			"desc": "source_checks.py 先用 require_visible 判可见性，再查关联、版本和确认；错误代码来自第 04 步。第 10 步的 service 会调用它（本页 §4）。"},
		{"label": "验收", "order": ["tsupport", "tests", "identity", "perm", "source", "audit"],
			"desc": "规则测试用内存数据和固定时钟；少量集成测试读真实 JSON、写临时 SQLite（本页 §6）。"},
	],
}
