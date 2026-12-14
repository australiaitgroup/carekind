# CLAUDE.md — carekind_w8.ports

> 层级：功能模块 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/carekind_w8/ports/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 05 步的数据访问接口：service 要数据时能调用的操作（`interfaces.py`，typing.Protocol）和与存储无关的记录类型（`records.py`）。内存 fake 在 `tests/fakes/`；JSON / SQLite 真实实现在 `../adapters/`（第 06 步）；W7 连接模块在 `../adapters/w7_policy.py`（第 07 步）。第 08 步新增 `PersonnelSource` 接口和 PrincipalRecord、ShiftAssignmentRecord、PersonnelFacts，供 `../access/identity.py` 算出可信身份。说明文档 docs/repository-contracts.md。

## 本目录特有的规则（在根目录规则之外）
- 只导入标准库和 `carekind_w8.domain`；不导入 adapters、MCP SDK、sqlite3、json、文件读取代码、W7（rag/eval）或 cli。tests/test_ports_boundaries.py 会检查
- 只为四个目标用例加最小操作；不加通用 CRUD、execute_sql、万能 query
- 读取语义固定：不存在和范围外都返回 None；列表没有记录返回空 tuple；故障抛 DataAccessError，不能返回 None 或空 tuple 冒充
- 范围只经 AccessScope / policy_role 传入，由可信上层算好（第 08 步起由 access/identity.py 从 PersonnelFacts 算出）；接口不接收调用者提交的 role 或 organisation_id。"在范围内"只在 AccessScope 的三个 includes_* 方法里定义，每条先比对机构
- 记录是 frozen dataclass，集合字段只收 tuple；service 拿不到原始 JSON 字典或数据库连接
- Draft、初始版本、幂等记录、成功审计必须在同一个 DraftUnitOfWork 里提交；幂等作用域 = 机构 + 主体 + 用例 + key；拒绝/失败审计走 AuditPort，写入失败不能静默忽略
- 不在这里判断角色、确认状态、版本或组装 Draft 正文（service 的事）；不改第 04 步 domain 的类型
- 改了接口或语义：同步 docs/repository-contracts.md、`docs/5 repository-contracts.html`、tests/contracts/、../adapters/，并重新跑全部测试

## 关键函数（大函数登记）
- `AccessScope.includes_resident / includes_shift / includes_task(record) -> bool` — "在范围内"的唯一定义：先比机构；住户看分配的住户、班次看分配的班次、任务还要求 assigned_staff_id 是当前主体
- `DraftUnitOfWork.commit() -> None`（接口约定）— 全部提交或全部不生效；缺当前版本的 Draft 拒绝；同一幂等作用域已有记录抛 IdempotencyKeyTaken
- `unverified_effective_date_notes(hits, as_of)`、`no_match_reason(policy_role, as_of)` — 政策检索两句说明的唯一写法，fake 和 W7 bridge 共用

## 测试与验收
- tests/contracts/ 的共用契约测试（内存 fake 36 项，2026-12-13 全部通过）；tests/test_ports_boundaries.py 3 项
- 第 06 步：JSON 实现 17 项、SQLite 实现 15 项运行同一组契约并通过（2026-12-14，tests/contracts/test_storage_adapters.py）
- 第 07 步：W7 连接模块运行 PolicySearchContract 适用的 2 项并通过（3 项只适用于 fake，按设计跳过；tests/contracts/test_w7_policy_contract.py）；本步没有改这里的接口

## 相关
- ../../../docs/repository-contracts.md
- ../domain/CLAUDE.md
