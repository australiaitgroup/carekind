# W8 测试

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
W8 课程练习的自动化测试，只用标准库 `unittest`。

## 内容
- `test_validate_fixtures.py` — 第 03 步：正式合成数据能通过校验；从正式数据复制到临时目录后故意改坏（重复 ID、引用不存在的住户、任务与住户机构不一致、转录住户与任务不一致、current_version 不存在、确认指向不存在的版本等），确认校验器能发现
- `contracts/` — 第 05 步：可复用的接口契约测试。`read_contracts.py`、`write_contracts.py` 是共用断言，`test_memory_fakes.py` 让内存 fake 运行它们，`test_seed_matches_fixtures.py` 核对种子数据和 fixtures、W7 运行记录一致；第 06 步的 `test_storage_adapters.py` 让 JSON 和 SQLite 实现运行同一组共用断言；第 07 步的 `test_w7_policy_contract.py` 让 W7 连接模块运行政策检索的共用断言
- `adapters/` — 第 06 步：真实存储的专项测试（坏文件、固定快照、跨进程读回、回滚无残留、并发抢同一防重复编号）；第 07 步：W7 连接模块和 W7 导入的专项测试（不加载真实模型）
- `access/` — 第 08 步：可信身份和范围、权限矩阵和两层判断、来源检查、审计规则（内存 fake + 固定时钟；少量真实 JSON 和临时 SQLite）
- `services/` — 第 09 步：三个只读 service 和组装入口（内存 fake + 固定时钟；真实 JSON + 临时 SQLite 集成；真实 W7 冒烟测试默认跳过，`W8_RUN_W7_SMOKE=1` 才运行）
- `drafts/` — 第 10 步：createProgressNoteDraft（内存 fake + 固定时钟；真实 JSON + 临时 SQLite 集成，含两个连接、两个进程的竞争；不加载模型）
- `fakes/` — 第 05 步：只供测试的内存 fake（不读文件、不连数据库、不调用 W7）
- `test_ports_boundaries.py` — 第 05 步：接口和 fake 不依赖 MCP、SQLite、文件读写或 W7
- `test_domain_contracts.py` — 第 04 步：调用约定的输入校验（空 ID、错误类型、非法日期、不合法的 top_k 和版本号、身份和审核字段被拒绝）、错误代码能区分、内部诊断不外泄、输出能转成 JSON、domain 不依赖 MCP 和数据库。只验证契约，不是权限测试

## 怎么用
从仓库根目录开始：
```bash
cd 06-app-development/engineering/w8-data-service-mcp
.venv/bin/python -m unittest discover -s tests -v
```
最后一行是 `OK (skipped=4)` 表示全部通过（2026-12-14 实测 271 项；跳过的 3 项是只适用于内存 fake 的政策题，1 项是默认不运行的真实 W7 冒烟测试，-v 输出写明原因）。必须在 W8 目录运行，因为第 05 步的测试从 `tests.contracts`、`tests.fakes`、`tests.access`、`tests.services` 导入。测试不会修改 `fixtures/` 里的正式数据。
