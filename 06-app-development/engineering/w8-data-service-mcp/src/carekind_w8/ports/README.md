# carekind_w8.ports

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 05 步：数据访问接口。业务程序（以后的 service）只依赖这里定义的操作，不知道数据存在 JSON、SQLite 还是 W7 索引。

**这里只有接口。** 实现在别处：测试用的内存 fake 在 `tests/fakes/`（第 05 步）；读 JSON、写 SQLite 的真实实现在 `../adapters/`（第 06 步）；W7 bridge 在第 07 步。

## 内容
- `interfaces.py` — 7 个接口：`ResidentRepository`、`TaskRepository`、`TranscriptRepository`、`PolicySearchPort`、`DraftStore` / `DraftUnitOfWork`、`AuditPort`、`Clock`；第 08 步加 `PersonnelSource`（读人员和班次分配）
- `records.py` — 与存储无关的数据类型：数据范围 `AccessScope`、住户/班次/任务/转录记录、Draft 和版本、幂等作用域和记录、审计事件、两种异常；第 08 步加人员记录 `PrincipalRecord`、班次分配 `ShiftAssignmentRecord` 和 `PersonnelFacts`
- `__init__.py` — 包说明

## 怎么用
说明文档：[`../../../docs/repository-contracts.md`](../../../docs/repository-contracts.md)（阅读版 `docs/5 repository-contracts.html`）。测试：从仓库根目录 `cd 06-app-development/engineering/w8-data-service-mcp`，再运行 `.venv/bin/python -m unittest discover -s tests -v`。
