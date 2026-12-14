# CLAUDE.md — W8 Data Service + MCP 课程练习

> 层级：子部门 / 功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 8 周课程练习：合成业务数据的数据层、service 和 MCP。教学用途，不是 App 代码。已完成第 01 步（盘点）、第 02 步（边界、环境、依赖、doctor）、第 03 步（合成数据 fixtures/、只读校验命令、unittest）、第 04 步（调用约定 src/carekind_w8/domain/、docs/contracts.md）、第 05 步（数据访问接口 src/carekind_w8/ports/、内存 fake tests/fakes/、共用契约测试 tests/contracts/、docs/repository-contracts.md）、第 06 步（JSON 读取 / SQLite 写入的真实实现 src/carekind_w8/adapters/、课堂演示 cli/storage_demo.py、tests/adapters/、docs/storage-adapters.md）、第 07 步（W7 政策检索连接模块 src/carekind_w8/adapters/w7_*.py、演示 cli/policy_demo.py、docs/w7-policy-bridge.md）、第 08 步（共用的身份、权限、审计规则 src/carekind_w8/access/、演示 cli/access_demo.py、tests/access/、docs/permission-matrix.md）、第 09 步（三个只读 service src/carekind_w8/services/、组装入口 src/carekind_w8/wiring.py、演示 cli/direct_demo.py、tests/services/、docs/read-services.md）和第 10 步（createProgressNoteDraft：services/create_draft.py、draft_body.py、wiring.build_draft_session、演示 cli/draft_demo.py、tests/drafts/、docs/create-draft-service.md）；还没有 MCP server，不做人工审核 / 确认 / 发布，也不生成回答。第 06 步 storage_demo 写进 SQLite 的只是存储演示，不是业务功能；第 10 步的草稿是待人工审核的本地教学草稿。课程维护人 Alex（不是产品数据 owner）。

## 在这里通常要做的事
- 按课程步骤推进；每一步开始前先读 docs/data-inventory.md、docs/scope-and-decisions.md、docs/fixtures-guide.md、docs/contracts.md、docs/repository-contracts.md、docs/storage-adapters.md、docs/w7-policy-bridge.md、docs/permission-matrix.md、docs/read-services.md 和 docs/create-draft-service.md
- 改了 fixtures/ 后运行 `.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures` 和 `.venv/bin/python -m unittest discover -s tests -v`（都在 W8 目录运行）
- 运行代码一律用 `.venv/bin/python`（Python 3.12）；先跑 `.venv/bin/python -m carekind_w8.cli.doctor`

## 本目录特有的规则（在根目录规则之外）
- 一次只做当前课程步骤要求的内容；不提前创建 MCP server；createProgressNoteDraft 只创建 status=draft、review_required=true 的草稿，不实现确认、发布或审核
- 创建 Draft 只经 services/create_draft.py：复用 parse_*_input、data_scope_for、check_draft_sources、DraftUnitOfWork、AuditRecorder 和 respond，不另写权限判断、来源检查、SQL 事务或响应格式；正文只用 draft_body.py 的固定模板，不调用模型
- 身份和权限只经 src/carekind_w8/access/：principal_id 只来自受控入口（本地教学身份注入，不是登录），role、机构、范围从 principals.json + shifts.json 算；service 复用 run_audited / run_audited_read、check_draft_sources 和审计规则，不另写一套
- 用例的输入输出和错误代码以 src/carekind_w8/domain/ 为准；Principal 来自可信入口，不来自请求参数
- 取数和写入以 src/carekind_w8/ports/ 为准；新的存储实现必须继承 tests/contracts/ 的共用契约测试运行，只有 fake 通过时不能写成真实 adapter 已通过
- 数据校验通过不等于权限或业务功能通过；后续业务测试场景（docs/fixtures-guide.md §6）在实现前只能标"业务逻辑尚未实现"
- 只用全合成数据：住户、员工、转录都必须是明显虚构的，不放真实机构、人员、住户或健康信息
- 可以只读复用 `../w7-policy-rag/`，但不修改 W7 的源码、corpus、artifacts、runs、题库或冻结清单
- 导入 W7 只经过 src/carekind_w8/adapters/w7_loader.py：调用 W7 的 load_index / retrieve，不重写筛选、向量化或排序；W8 代码只放在 `carekind_w8` 包里，不建顶层 `rag`/`eval` 包；路径从 `__file__` 推算，不依赖当前目录；导入 W7 时不写 .pyc。细节见 docs/scope-and-decisions.md §7
- 依赖：直接依赖在 pyproject.toml 精确固定，全部版本在 requirements.lock。W7 的 embedding 三件套（sentence-transformers / transformers / torch）不能单独升级；改依赖要重新生成锁并跑 pip check 和 doctor
- 不要从课程大纲或 PRD 推断功能已经存在；结论必须能指到代码、数据或运行记录。没执行检索就不能写"检索已验证"；普通测试里的 VectorEchoEmbedder 是测试替身，不能写成真实检索证据，真实对照用 policy_demo compare，记录只写进 var/<新目录>/
- SQLite 演示库只放在 `var/<新目录>/`（已被 .gitignore 忽略）；不清空、不覆盖已有数据库，重复演示换新目录；测试只用临时目录
- JSON 用固定快照：同一进程不重新读取 fixtures；不要声称 SQLite 事务保护 JSON，也不要用"提交前再读一次 JSON"冒充解决了版本时间差（docs/storage-adapters.md §7）
- Python、JSON、SQLite、MCP 是课程的教学选择，不是产品技术栈，产品技术栈以 `../adr/` 为准
- 不读取或展示 `.env` 中的密钥；调用模型前先得到用户同意；不自动下载模型
- doctor 保持只读：不打印密钥或环境变量，不安装依赖，不联网，不写数据

## 关键文件
- docs/data-inventory.md — 第 01 步数据盘点
- docs/scope-and-decisions.md — 第 02 步教学边界、定义、技术选择、W7 复用方式
- pyproject.toml、requirements.lock — 依赖配置和锁（macOS arm64 + CPython 3.12 上验证）
- src/carekind_w8/cli/doctor.py — 环境检查入口
- fixtures/ — 第 03 步合成数据；docs/fixtures-guide.md — 数据说明
- src/carekind_w8/cli/validate_fixtures.py — 合成数据校验（最小数据约定）；tests/ — unittest
- src/carekind_w8/domain/ — 第 04 步调用约定；docs/contracts.md — 说明
- src/carekind_w8/ports/、tests/fakes/、tests/contracts/ — 第 05 步接口、内存 fake、共用契约测试；docs/repository-contracts.md — 说明
- src/carekind_w8/adapters/、src/carekind_w8/cli/storage_demo.py、tests/adapters/、tests/contracts/test_storage_adapters.py — 第 06 步真实实现、课堂演示和测试；docs/storage-adapters.md — 说明
- src/carekind_w8/adapters/w7_loader.py、w7_policy.py、w7_policy_mapping.py、cli/policy_demo.py、cli/policy_compare.py、tests/adapters/test_w7_*.py、tests/contracts/test_w7_policy_contract.py — 第 07 步；docs/w7-policy-bridge.md — 说明；docs/page-build/ — 第 07、08、09、10 步网页的取证和生成脚本
- src/carekind_w8/access/、src/carekind_w8/cli/access_demo.py、tests/access/ — 第 08 步；docs/permission-matrix.md — 说明
- src/carekind_w8/services/、src/carekind_w8/wiring.py、src/carekind_w8/cli/direct_demo.py、tests/services/ — 第 09 步；docs/read-services.md — 说明；service 只依赖 domain、ports、access，具体 JSON / SQLite / W7 对象只在 wiring.py 创建
- src/carekind_w8/services/create_draft.py、draft_body.py、wiring.build_draft_session、src/carekind_w8/cli/draft_demo.py、tests/drafts/ — 第 10 步；docs/create-draft-service.md — 说明

## 不要做
- 不要把这里的代码或数据放进 App submodule（`06-app-development/app/`）
- 不要把 W7 的运行记录说成业务审计
- 不要用系统默认的 Python 3.15 或全局环境运行（torch 2.8.0 没有 3.15 的安装包）

## 相关
- ../w7-policy-rag/CLAUDE.md
- docs/PRD.md §6.2、§6.3、§9
