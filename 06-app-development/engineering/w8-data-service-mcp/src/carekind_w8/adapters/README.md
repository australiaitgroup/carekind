# carekind_w8.adapters

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 05 步接口的真实实现。第 06 步：一个从 `fixtures/` 的 JSON 文件读住户、班次、任务和转录；一个把草稿、草稿版本、防重复提交记录和审计写进 SQLite 数据库。第 07 步：W7 连接模块，经 W7 自己的筛选、向量化和排序做真实政策检索，只返回证据片段，不生成回答。只用于教学，不是产品技术栈。

## 内容
- `json_fixtures.py` — 找 fixtures 目录、读文件、固定快照；住户、任务、转录三个读取实现
- `json_parsing.py` — 把 JSON 字段逐个检查后变成 `ports/records.py` 的记录
- `sqlite_schema.py` — 五张表的建表语句和"记录 ↔ 一行"的转换
- `sqlite_store.py` — 建库、领草稿编号、一个事务提交或全部撤销、独立审计、只读读回
- `w7_loader.py` — 第 07 步：找到同级的 W7 目录、检查同名 rag / eval 包、导入 W7 模块且不写 .pyc；整个 W8 只有它管理 W7 导入
- `w7_policy.py` — 第 07 步：`W7PolicySearch`，调用 W7 `load_index()` / `retrieve()`；索引和模型第一次用到时才加载、之后复用；故障报 `DataAccessError`
- `w7_policy_mapping.py` — 第 07 步：W7 结果 → `PolicySearchResult`；去掉内部诊断，只为返回片段写"未验证"说明
- `system_clock.py` — 第 09 步：`SystemClock`，本机带时区的时间（去掉微秒），由 `wiring.py` 注入给审计；测试用固定时钟
- `__init__.py` — 包说明

## 怎么用
说明文档：[`../../../docs/storage-adapters.md`](../../../docs/storage-adapters.md)（阅读版 `docs/6 storage-adapters.html`）。课堂演示和测试命令见 [W8 README](../../../README.md) 的"运行第 06 步"。第 07 步说明：[`../../../docs/w7-policy-bridge.md`](../../../docs/w7-policy-bridge.md)（阅读版 `docs/7 w7-policy-bridge.html`），命令见 README 的"运行第 07 步"。

**注意**：JSON 在第一次查询时读入并固定，同一个进程不重新读取；改了 `fixtures/` 要重新运行命令。写入演示只是存储操作，不是"根据已确认转录创建草稿"的业务功能。
