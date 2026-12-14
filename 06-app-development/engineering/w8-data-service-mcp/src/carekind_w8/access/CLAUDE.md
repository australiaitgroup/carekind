# CLAUDE.md — carekind_w8.access

> 层级：功能模块 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/carekind_w8/access/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 08 步的共用规则：可信身份和 AccessScope 的计算、权限矩阵、两层判断、创建 Draft 前的来源检查、统一审计。供第 09、10 步的 service 复用（第 09 步的三个只读 service 通过 run_audited 使用；第 10 步的 createProgressNoteDraft 使用 check_draft_sources、reject、abandon_draft_and_reject、draft_success_event 和新增的 record_draft_replay）。说明见 docs/permission-matrix.md。

## 本目录特有的规则（在根目录规则之外）
- 只导入标准库、`carekind_w8.domain`、`carekind_w8.ports` 和本包；不导入 sqlite3、json、文件读取、MCP、W7、adapters、cli（tests/access/test_access_boundaries.py 检查）
- principal_id 只来自受控入口；role、organisation_id、范围只从 PersonnelFacts 算，不接收请求里的值；文档和输出要写明这是本地教学身份注入，不是登录
- 数据对不上就抛 IdentityConfigError：不给默认权限，不"尽量算出一部分"
- 权限矩阵只定义在 ROLE_PERMISSIONS 一处；"在范围内"只用 AccessScope.includes_*，不另写一套
- 第一层 ACCESS_DENIED 只看角色，不看对象 ID；第二层不存在和不可见对外完全相同
- 来源检查顺序固定：可见性 → 关联（INVALID_ARGUMENT）→ VERSION_CONFLICT → CONFIRMATION_REQUIRED；不生成 Draft 正文、不做幂等重放
- allowed 只表示操作已经执行；权限通过本身不写审计。Draft 的成功审计只走 DraftUnitOfWork；denied / failed 走独立 AuditPort，创建 Draft 时先 rollback
- 审计失败一律对外 DEPENDENCY_UNAVAILABLE，不返回资料；原错误代码留在 internal_detail，审计错误挂 __cause__；不能吞掉
- 审计和公开错误只写 ID、代码和固定说明，不写转录正文、住户资料、政策全文、密钥或完整请求
- 不声称固定快照解决了实时并发

## 关键函数（大函数登记）
- `build_trusted_identity(principal_id, facts) -> TrustedIdentity` — 核对身份存在、角色；staff 算 AccessScope，family 只核对 related_resident_ids；不变量：任何不一致都抛 IdentityConfigError
- `staff_assignments(record, facts) -> tuple[ShiftAssignmentScope, ...]` — principals.assigned_shift_ids 与 shifts.assignments 必须互相对应（班次存在、同机构、有且只有一条本人的分配、没有多出的班次），住户存在且同机构
- `check_draft_sources(request, resident, task, transcript) -> TranscriptSourceRef` — 可见性 → 关联 → 版本 → 确认；不变量：不可见时不透露版本或确认状态
- `run_audited(recorder, identity, use_case, request_id, operation) -> Result` — 第 09 步新增：operation 拿到空的 resource_ids 列表并边执行边追加；成功 → allowed；ContractError → denied；DataAccessError → failed（DEPENDENCY_UNAVAILABLE）；不变量：每次调用恰好写一行审计，审计失败不返回结果
- `run_audited_read(recorder, identity, use_case, request_id, resource_ids, field, read) -> Result` — run_audited 的包装：角色 → 范围 → 读取 → 可见性 → allowed 审计 → 返回；行为与第 08 步相同
- `AuditRecorder.record_draft_replay(identity, request_id, draft_id, transcript_id) -> None` — 第 10 步新增：重放写 allowed，resources 是 (draft_id, transcript_id, REPLAY_MARK)；写不进去 → DEPENDENCY_UNAVAILABLE（不删除已有草稿）
- `AuditRecorder.reject(...) -> ContractError` — 写 denied / failed；审计失败时返回 DEPENDENCY_UNAVAILABLE（内部保留原代码）
- `abandon_draft_and_reject(unit, recorder, identity, request_id, resource_ids, error) -> ContractError` — 先 rollback 草稿事务，再写拒绝 / 失败审计

## 测试与验收
- tests/access/：身份 18、权限 13、来源检查 12、审计 15（含真实 SQLite 5 项）、依赖边界 2，共 60 项（2026-12-14 通过；全部 233 项 OK，skipped=3）
- 课堂演示 cli/access_demo.py 9 个场景实际运行，输出保存在 docs/8 permission-matrix.html

## 相关
- ../../../docs/permission-matrix.md
- ../../../docs/contracts.md（检查顺序、错误代码）
