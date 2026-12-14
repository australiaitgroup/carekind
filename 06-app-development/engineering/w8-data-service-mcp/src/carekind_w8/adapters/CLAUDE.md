# CLAUDE.md — carekind_w8.adapters

> 层级：功能模块 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/carekind_w8/adapters/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 06 步的真实存储实现：读 `fixtures/` JSON 的 ResidentRepository、TaskRepository、TranscriptRepository（`json_fixtures.py`、`json_parsing.py`），写 SQLite 的 DraftStore、DraftUnitOfWork、AuditPort（`sqlite_schema.py`、`sqlite_store.py`），说明 docs/storage-adapters.md；第 07 步的 PolicySearchPort W7 实现（`w7_loader.py`、`w7_policy.py`、`w7_policy_mapping.py`），说明 docs/w7-policy-bridge.md；第 09 步的 Clock 实现 `system_clock.py`（由 wiring.py 注入审计）。

## 本目录特有的规则（在根目录规则之外）
- 只导入标准库、`carekind_w8.domain`、`carekind_w8.ports`；不用 import 语句导入 cli、MCP、W7 或模型库。tests/adapters/test_adapter_boundaries.py 会检查
- W7 只由 w7_loader.py 在运行时导入：路径从 __file__ 推算；导入前查同名 rag / eval，导入时 dont_write_bytecode，导入后核对来源；只有它改 sys.path（test_w7_loader.py 检查）
- W7 连接模块不重写筛选、向量化、排序或索引校验，全部调用 W7；对 W7 输出只核对、不修补（不合约定 → DataAccessError）
- 对外结果不带 W7 的 filtering、counts、timings；unverified 和 no_match_reason 用 ports/records.py 的统一写法，只针对返回片段
- 导入模块、创建 W7PolicySearch 不加载模型；模型只从本机缓存离线加载，不下载；不调用生成式模型
- 读取语义和 fake 完全一样：不存在 / 范围外 → None，空列表 → ()；范围只用 AccessScope 的 includes_* 判断
- 文件缺失、JSON 损坏、字段无效 → DataAccessError，不能当作"没有记录"；错误信息只写文件、记录 ID、字段，不写内容
- fixtures 目录只来自构造参数（默认 W8 的 fixtures/），查询参数里的 ID 永远不拼进路径
- 固定快照：第一次 load() 一次读完 6 个文件（第 08 步起含 principals.json），之后不重新读取；失败不缓存。不要加"提交前再读一次 JSON"——它不能消除版本时间差（docs/storage-adapters.md §7）
- SQLite 只用标准库 sqlite3；SQL 一律参数化；四类成功写入在同一个 `BEGIN IMMEDIATE … COMMIT` 里，任何失败 ROLLBACK
- 幂等冲突由主键（机构 + 主体 + 用例 + key）判定，不能改成"先查再写"；草稿编号由 draft_id_sequence 领取并立即提交，不复用
- 独立审计 record() 用自己的短事务；写入失败抛 DataAccessError，不能吞掉
- 正式代码里不放故障开关；故障注入只在 tests/adapters/support.py
- 不在这里判断角色、确认状态、版本，也不实现同 key 重放 / 冲突映射（service 的事）
- 不创建或覆盖已有数据库文件：create_database 遇到已有文件就拒绝

## 关键函数（大函数登记）
- `load_snapshot(directory) -> FixtureSnapshot` — 读 6 个文件（manifest、principals、residents、shifts 含 assignments、tasks、transcripts）、算 SHA-256、解析成记录；全部成功才返回；不变量：manifest.synthetic 必须为 true
- `JsonFixtureStore.load() -> FixtureSnapshot` — 第一次调用时固定快照，之后返回同一份
- `SqliteDraftStore.write_all(staged) -> None` — 一个事务插入 Draft → 版本 → 幂等记录 → 成功审计；主键冲突 → IdempotencyKeyTaken，其他 → DataAccessError；失败时 ROLLBACK
- `SqliteDraftStore.record(event) -> None` — 独立审计，单独提交
- `create_database(path) -> None` — 以独占方式新建文件并建表；建表失败只删除自己刚建的文件
- `read_database(path) -> DatabaseContents` — 只读读回，只给测试和课堂演示用，不属于接口
- `load_w7_modules(w7_dir=W7_DIR) -> W7Modules` — 第一次导入 W7、之后复用；每次都核对 rag.* / eval.* 来自 W7；冲突或缺失 → DataAccessError
- `W7PolicySearch.search(query, policy_role) -> PolicySearchResult` — 第一次读并校验索引（W7 load_index），调用 W7 retrieve；同一实例复用索引和模型；索引 / 模型 / 检索故障 → DataAccessError；不变量：没有候选块时不加载模型
- `to_policy_search_result(raw, query, policy_role) -> PolicySearchResult` — 核对回显、排名、角色、未验证说明后转换；不变量：结果里不出现未返回块的编号

## 测试与验收
- tests/contracts/test_storage_adapters.py：共用契约 JSON 17 项、SQLite 15 项；tests/adapters/ 专项 24 项（2026-12-14 全部 143 项通过）
- 变异检查 8 处全部被抓到（docs/storage-adapters.md §8）
- 第 07 步：tests/adapters/test_w7_policy.py 15 项、test_w7_loader.py 10 项、tests/contracts/test_w7_policy_contract.py 5 项（3 项按设计跳过）；变异 8 处全抓到；真实模型对照用 cli/policy_demo.py compare 单独运行（2026-12-14 family、staff 与 W7 原始入口一致，docs/w7-policy-bridge.md §9）

## 相关
- ../../../docs/storage-adapters.md
- ../../../docs/w7-policy-bridge.md
- ../ports/CLAUDE.md
