# W8 tests/contracts

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 05 步：同一组接口测试，可以给每一种实现（现在的内存 fake，以后的 JSON / SQLite adapter、W7 bridge）重复使用，不用为每个实现复制一套断言。

## 内容
- `read_contracts.py`、`write_contracts.py` — 共用断言：范围内取数、范围外和不存在一样、空列表、故障不伪装成"没有结果"、返回值不能改存储、转录版本和确认准确、政策来源不丢、幂等作用域、整体提交和回滚、独立审计
- `seed.py` — 测试数据：从第 03 步 fixtures 抄写的记录，以及 W7 已保存运行记录里的 3 个政策片段
- `test_memory_fakes.py` — 让内存 fake 运行共用断言
- `test_storage_adapters.py` — 第 06 步：让 JSON 和 SQLite 实现运行共用断言（只写工厂，不复制断言）
- `test_w7_policy_contract.py` — 第 07 步：让 W7 连接模块运行政策检索的共用断言（故障约定 + 形状约定）；只适用于 fake 的 3 项明确跳过
- `test_seed_matches_fixtures.py` — 核对种子数据和 fixtures、W7 运行记录一致

## 怎么用
从仓库根目录开始：
```bash
cd 06-app-development/engineering/w8-data-service-mcp
.venv/bin/python -m unittest tests.contracts.test_memory_fakes tests.contracts.test_seed_matches_fixtures -v
```
运行过这些测试的实现：内存 fake（全部 36 项）；JSON 实现（读取 17 项）和 SQLite 实现（写入 15 项）在第 06 步运行并通过（`.venv/bin/python -m unittest tests.contracts.test_storage_adapters -v`）。政策检索：W7 连接模块在第 07 步运行了适用的 2 项并通过，3 项"预先放入片段"的题按设计跳过（`.venv/bin/python -m unittest tests.contracts.test_w7_policy_contract -v`）。
