# carekind_w8 包

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
W8 课程练习的 Python 包。目前有环境检查（第 02 步）、合成数据校验（第 03 步）四个功能的调用约定（第 04 步）、数据访问接口（第 05 步）、读 JSON / 写 SQLite 的真实实现（第 06 步）、W7 政策检索连接模块（第 07 步）、共用的身份、权限、审计规则（第 08 步）和三个只读 service、组装入口（第 09 步），创建待人工审核 Draft 的 service（第 10 步）；MCP server 在后续步骤加入。

## 内容
- `cli/` — 命令行入口：`doctor`、`validate_fixtures`、第 06 步课堂演示 `storage_demo`、第 07 步政策检索演示 `policy_demo`、第 08 步权限检查演示 `access_demo`、第 09 步直接调用 service 的演示 `direct_demo`、第 10 步创建 Draft 的演示 `draft_demo`
- `domain/` — 调用约定：输入输出、可信身份、错误代码（不含业务逻辑）
- `ports/` — 数据访问接口：业务程序要数据时能调用哪些操作（只有接口）
- `adapters/` — 接口的真实实现：读 `fixtures/` 的 JSON、写 SQLite（第 06 步），经 W7 做政策检索（第 07 步）；第 08 步还读人员和班次分配（`JsonPersonnelSource`）
- `access/` — 第 08 步：可信身份和 AccessScope 的计算、权限矩阵、两层判断、来源检查、统一审计（纯规则，本地教学身份注入，不是登录）；第 09 步新增 `run_audited`
- `services/` — 第 09 步：getResidentContext、getShiftTasks、searchPolicy 三个只读 service 和响应包装 `respond`；第 10 步：createProgressNoteDraft（`create_draft.py`、固定模板正文 `draft_body.py`）（只依赖 domain、ports、access）
- `wiring.py` — 第 09 步组装入口：唯一创建 JSON、SQLite、W7 具体对象并注入 service 的地方；第 10 步新增 `build_draft_session`

## 怎么用
`.venv/bin/python -m carekind_w8.cli.doctor`（在任何目录运行都可以）。

在 W8 目录运行 `.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures` 校验合成数据。
