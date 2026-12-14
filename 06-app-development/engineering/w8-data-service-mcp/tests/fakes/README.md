# W8 tests/fakes

Owner: Alex（课程维护人） · Last reviewed: 13/12/2026

## 用途
第 05 步：只供测试和课堂演示的内存 fake。它们用 Python 字典和列表实现数据访问接口，让契约测试可以在没有文件、数据库和 W7 的情况下运行。

## 内容
- `memory_reading.py` — `InMemoryResidentRepository`、`InMemoryTaskRepository`、`InMemoryTranscriptRepository`、`PreparedPolicySearch`（按角色和问题原样查表，不是语义检索）、`FixedClock`
- `memory_writing.py` — `InMemoryDraftStore`：Draft 写入边界和审计，可以注入写入故障来演示回滚

## 怎么用
不直接运行；由 `tests/contracts/test_memory_fakes.py` 使用。fake 通过测试只说明 fake 符合接口约定，**不说明**任何真实存储已经可用。
