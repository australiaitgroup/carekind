# carekind_w8.cli（命令行入口）

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
W8 的命令行入口：环境检查 doctor、合成数据校验 validate_fixtures、第 06 步课堂演示 storage_demo、第 07 步政策检索演示 policy_demo、第 08 步权限检查演示 access_demo、第 09 步直接调用 service 的演示 direct_demo、第 10 步创建 Draft 的演示 draft_demo。

## 内容
- `doctor.py` — 检查 Python 解释器和 `.venv`、本课依赖的版本与导入、`pip check`、SQLite、W7 资源文件和模块导入、W7 已知问题，并列出尚未验证的部分

## 怎么用
```bash
.venv/bin/python -m carekind_w8.cli.doctor          # 运行检查
.venv/bin/python -m carekind_w8.cli.doctor --help   # 看说明
```
退出码 0 = 没有失败项（可能有警告）；1 = 至少一项失败。结果怎么看见 [W8 README](../../../README.md)。

- `validate_fixtures.py` — 只读检查 `fixtures/` 的 JSON 结构、ID 引用、机构和分配关系、转录版本与确认、manifest。在 W8 目录运行：

```bash
.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures
```
退出码 0 = 数据合法；1 = 有错误（逐条列出文件 · 记录 ID · 字段：原因）；2 = 找不到目录。数据说明见 [docs/fixtures-guide.md](../../../docs/fixtures-guide.md)。

- `storage_demo.py` — 第 06 步课堂演示：`query`（从真实 fixtures 查询）、`init` / `save`（新建数据库并写入一组教学草稿数据）、`show`（另一个进程只读读回）、`fail`（独立故障库里中途失败）、`record-failure`（单独记录失败审计）。必须在 W8 目录运行，完整命令和预期结果见 [W8 README](../../../README.md) 的"运行第 06 步"。写入只是存储演示，不是业务功能；已有数据库不会被清空或覆盖。

- `policy_demo.py` — 第 07 步课堂演示：`search`（用指定角色做一次真实政策检索，看片段、排名、出处和原文核对）、`repeat`（同一个连接实例连续查询，看索引和模型只加载一次）、`compare`（W7 原始入口和 W8 连接模块对照，记录写进 `--run-dir`）、`fault`（改坏索引副本，看到 DataAccessError）。会加载本机缓存的向量模型（离线，不下载），不调用生成式模型；`--role` 是教学输入，不代表认证已实现。完整命令见 [W8 README](../../../README.md) 的"运行第 07 步"
- `policy_compare.py` — 第 07 步：`compare` 用的逐字段对照（分数容差 1e-6），记录索引哈希、模型版本、环境和耗时

- `access_demo.py` — 第 08 步课堂演示（【权限检查演示】【规则检查演示】，不是业务功能）：`identity`（从 principal_id 算出身份和范围）、`check`（读取前的两层判断 + 审计，审计写进 `--run-dir` 的 access-audit.sqlite3）、`policy-role`（政策检索角色，不检索）、`audit-fault`（新建故障库，审计写不进去时不返回资料）、`transcripts`（三种转录状态和来源检查，不创建 Draft）。`--principal` 是本地教学用的可信身份注入，不是登录。完整命令见 [W8 README](../../../README.md) 的"运行第 08 步"。
- `direct_demo.py` — 第 09 步课堂演示：经组装入口 `wiring.py` 直接调用三个只读 service（还没有 MCP）。`call`（调用一个 service，审计追加到 `--run-dir` 的 direct-audit.sqlite3）、`dependency-fault`（新目录里复制并改坏 W7 索引副本 → DEPENDENCY_UNAVAILABLE）、`audit-fault`（新目录里新建写不进审计的库 → 不返回资料）。每次打印身份、请求、对外响应、request_id、审计行和审计库的绝对路径。退出码：0 成功或故障按预期出现、1 被拒绝、2 身份无法建立或目录已有文件
- `draft_demo.py` — 第 10 步课堂演示：经组装入口 `wiring.build_draft_session` 直接调用 createProgressNoteDraft（还没有 MCP）。`create`（创建待人工审核的本地教学草稿，写进 `--run-dir` 的 drafts.sqlite3；再运行一次就是另一个进程的重放或冲突）、`show`（只读取证视图：正文、来源、状态、四类记录数、审计行；不是业务接口）、`fault`（新目录里新建装了触发器的库，草稿事务里某一步写不进去 → 没有半份草稿）。每次打印身份、请求、request_id、对外响应、draft_id / is_replay、四类记录数的变化、审计行和数据库的绝对路径。完整命令见 [W8 README](../../../README.md) 的"运行第 10 步"。退出码同 direct_demo
