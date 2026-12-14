# CLAUDE.md — W8 tests/fakes

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/tests/fakes/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 05 步的内存 fake：用字典和列表实现 `carekind_w8.ports` 的接口，只供测试和课堂演示（`docs/5 repository-contracts.html` 的演示数据由它们实际运行生成）。

## 本目录特有的规则（在根目录规则之外）
- 不接入任何正式运行入口；src/ 里的代码不能导入这里
- 数据只通过构造参数传入；不读 fixtures 或任何文件，不写文件，不连 SQLite，不调用 W7 或模型（tests/test_ports_boundaries.py 检查 import 和 open 调用）
- 构造时复制传入的序列；返回不可变记录和 tuple
- 故障注入：读取类 `unavailable=True`，写入类 `fail_at`（故障点列表在 memory_writing.py）；故障一律抛 DataAccessError
- PreparedPolicySearch 只是按 (policy_role, question) 查表，不能描述成 embedding 或语义检索
- 改了 fake 要重新跑 tests/contracts/ 和变异检查思路：故意改坏时测试必须失败

## 关键文件
- memory_reading.py — 住户、任务、转录的内存 repository，PreparedPolicySearch，FixedClock
- memory_writing.py — InMemoryDraftStore（DraftStore + AuditPort）和 unit of work

## 关键函数（大函数登记）
- `InMemoryDraftUnitOfWork.commit() -> None` — 在状态副本上写入 Draft、版本、幂等记录、审计，全部成功才替换正式状态；缺当前版本或幂等作用域已被占用时回滚并报错

## 不要做
- 不要用 fake 通过来证明 SQLite 事务、并发安全或 W7 检索
