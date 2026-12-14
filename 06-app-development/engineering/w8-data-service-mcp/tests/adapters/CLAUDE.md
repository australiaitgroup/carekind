# CLAUDE.md — W8 tests/adapters

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/tests/adapters/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 06 步真实存储的专项测试：共用契约测试覆盖不到的部分（真实 fixtures、坏文件、固定快照、跨连接 / 跨进程读回、回滚无残留、并发抢同一幂等编号、数据库约束、依赖方向）。共用契约的接入在 ../contracts/test_storage_adapters.py。第 07 步 W7 连接模块的专项测试（test_w7_policy.py、test_w7_loader.py、w7_support.py）也在这里，契约接入在 ../contracts/test_w7_policy_contract.py。

## 本目录特有的规则（在根目录规则之外）
- 只在临时目录里建 JSON 和 SQLite；不写 `fixtures/`、`var/` 或 W8 其他位置
- 故障注入只放在 support.py（触发器、改表名），正式代码里不加故障开关；无法复用 fake 故障点的地方要用真实存储测试补上，并在 docs/storage-adapters.md §8 说明
- 读回用原始 SQL 数行数（support.count_rows）或新连接，不只信 adapter 自己的返回值
- 并发测试必须让数据库约束决定胜负，不能靠测试里的锁或顺序
- 第 07 步：普通测试不加载真实向量模型，问题向量化只用 w7_support.VectorEchoEmbedder（测试替身），不能写成真实检索证据；W7 的索引只在临时副本上改；同名包冲突必须在子进程里制造，不污染测试进程

## 关键文件
- support.py — 临时 JSON 目录、复制真实 fixtures、FAULT_SQL 触发器、count_rows、sqlite_write_side
- test_json_fixtures.py — 11 项
- test_sqlite_store.py — 11 项（含另一个 Python 进程读回、两个线程抢同一编号）
- test_adapter_boundaries.py — 2 项
- w7_support.py — 临时索引副本、VectorEchoEmbedder、CountingFactory
- test_w7_policy.py — 15 项；test_w7_loader.py — 10 项（含子进程）

## 不要做
- 不要使用真实住户或员工信息；不要依赖测试的执行顺序
