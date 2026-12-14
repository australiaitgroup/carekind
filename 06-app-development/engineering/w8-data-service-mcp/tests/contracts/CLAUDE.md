# CLAUDE.md — W8 tests/contracts

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/tests/contracts/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 05 步的可复用接口契约测试。`*_contracts.py` 是共用断言（mixin，不继承 TestCase）；`test_*.py` 把具体实现接进来运行。

## 本目录特有的规则（在根目录规则之外）
- 共用断言只看行为和最终数据，不检查内部调用了哪个方法、几次
- 新的实现（例如第 07 步 W7 bridge）新建一个 test_*.py，继承适用的 mixin 并实现 build_* 工厂；不要复制断言
- 只对适用的实现运行相应测试（见 docs/repository-contracts.md §8.2）；没运行就不能写"通过"
- seed.py 是从 fixtures 手工抄写的种子；改 fixtures 或种子后 test_seed_matches_fixtures.py 必须仍然通过
- 写入测试用的 stage_creation 只是写入示范，不是 service，不检查角色、确认或版本

## 关键文件
- read_contracts.py — 住户、任务、转录、政策检索的共用断言和 assert_policy_result_invariants
- write_contracts.py — DraftUnitOfWork、AuditPort 的共用断言，StoredWrites / WriteSide
- seed.py — 种子记录、三名员工的 AccessScope、W7 已保存的 3 个政策片段
- test_memory_fakes.py — 内存 fake 接入（共用 36 项 + fake 自身 4 项）
- test_storage_adapters.py — 第 06 步：JSON（临时目录里的真实 JSON 文件）17 项、SQLite（临时数据库，故障由 tests/adapters/support.py 的触发器制造）15 项；政策检索见 test_w7_policy_contract.py
- test_w7_policy_contract.py — 第 07 步：W7 连接模块接 PolicySearchContract；三项需要预置片段的题用 unittest.skip 写明原因，另加 assert_policy_result_invariants 对真实 W7 筛选排序的检查（向量化用测试替身）
- test_seed_matches_fixtures.py — 种子与 fixtures、W7 运行记录一致

## 不要做
- 不要在这里读写正式 fixtures 以外的文件；不要修改 fixtures 或 W7
