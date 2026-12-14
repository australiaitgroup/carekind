# CLAUDE.md — carekind_w8.services

> 层级：功能模块 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/carekind_w8/services/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 09 步的三个只读 service（getResidentContext、getShiftTasks、searchPolicy）和响应包装 respond，说明见 docs/read-services.md；第 10 步的 createProgressNoteDraft（create_draft.py、draft_body.py），说明见 docs/create-draft-service.md。

## 本目录特有的规则（在根目录规则之外）
- 只导入标准库（draft_body 用 hashlib）、`carekind_w8.domain`、`carekind_w8.ports`、`carekind_w8.access` 和本包；不导入 sqlite3、json、文件读取、adapters、cli、wiring、W7、MCP（tests/services/test_services_boundaries.py 检查）
- 依赖从构造函数注入；每次调用传入 TrustedIdentity 和 request_id；身份字段不能来自请求
- 三个只读 service 的方法都经 `access.audit.run_audited`：输入解析也在审计边界内；每次调用恰好一行审计（allowed / denied / failed）；审计失败不返回资料
- 失败一律抛 ContractError；DataAccessError 由 run_audited 转成 DEPENDENCY_UNAVAILABLE；故障不能变成空结果
- 只返回第 04 步约定的字段；不返回 organisation_id、assigned_staff_id 等底层字段
- searchPolicy：角色只用 `policy_role_of`；不走 AccessScope；保留 hits、出处、未核实说明和 relevance_note；不生成回答；审计只记返回片段的 chunk_id，不记问题原文或片段正文
- 不加契约里没有的规则（例如"班次必须是今天"）；不为测试或演示在这里留后门，故障只在测试设施或演示自己新建的目录里制造
- createProgressNoteDraft 不经 run_audited：成功审计随草稿事务提交（draft_success_event + add_success_audit）；拒绝 / 失败先 rollback 再经 AuditRecorder.reject 写（abandon_draft_and_reject）；重放写 record_draft_replay
- createProgressNoteDraft 的检查顺序固定：解析 → 角色 → 防重复提交（重放判断在读来源之前）→ 读来源 + check_draft_sources → 正文 → 一个 unit of work 提交四类记录；正文和来源版本来自同一份通过检查的转录
- 提交时 IdempotencyKeyTaken：事务已结束，在新的 unit 里只读一次再比较指纹；不无限重试，其他存储错误都是故障
- 正文只用固定模板：不调用模型，不加诊断、推断、建议，不写任务标题或住户资料；status=draft、review_required=true、版本 1、不设审核人；对外响应不含正文和哈希
- 不接 MCP；不实现确认、发布、审核；不声称固定 JSON 快照解决了实时修改转录的并发

## 关键函数（大函数登记）
- `ResidentContextService.get_resident_context(identity, request_id, request) -> ResidentContext` — 解析 → resident_id 入审计 → data_scope_for → require_visible → to_resident_context；不变量：范围外、不存在、跨机构对外相同
- `ShiftTasksService.get_shift_tasks(identity, request_id, request) -> ShiftTasks` — 解析 → shift_id 入审计 → 班次可见 → 列任务 → check_tasks_in_scope → task_id 入审计 → to_shift_tasks；不变量：看不到的班次 ≠ 空列表；repository 交来范围外任务 → failed
- `PolicySearchService.search_policy(identity, request_id, request) -> PolicySearchResult` — 解析 → policy_role_of → search → 角色回显必须一致 → chunk_id 入审计；不变量：问题文字改变不了角色；空结果成功
- `respond(request_id, call) -> dict` — 只把 ContractError 转成 error_response，其他异常照常抛出
- `CreateDraftService.create_progress_note_draft(identity, request_id, request) -> ProgressNoteDraftCreated` — 解析 + 角色（拒绝 → denied）→ IdempotencyScope → _attempt（草稿事务：查 key → 读来源并检查 → render_draft_body → _stage → commit；IdempotencyKeyTaken → _reread_taken_key）→ 新建直接返回，已有则 _answer_existing（指纹不同 → IDEMPOTENCY_CONFLICT；相同 → record_draft_replay + is_replay=true）；不变量：失败时四类记录都不留下，重放不新增业务记录
- `render_draft_body(transcript, source) -> str` — 固定模板；source 必须等于 transcript 的当前版本，否则 ValueError

## 测试与验收
- tests/services/：最小场景 2、住户 7、任务 8、政策 7、共同要求 6、依赖边界 3、真实 JSON + SQLite 集成 4、真实 W7 冒烟 1（默认跳过），共 38 项（2026-12-14 通过，OK skipped=1；W8 全部 271 项 OK skipped=4；冒烟测试单独运行 1 项 OK）
- 课堂演示 cli/direct_demo.py 8 个场景实际运行，输出保存在 docs/9 read-services.html
- 第 10 步：tests/drafts/ 37 项（2026-12-14 通过；W8 全部 308 项 OK skipped=4）；依赖边界测试 test_services_boundaries.py 也覆盖 create_draft、draft_body；cli/draft_demo.py 8 个场景实际运行，输出保存在 docs/10 create-draft-service.html

## 相关
- ../../../docs/read-services.md
- ../../../docs/create-draft-service.md
- ../access/CLAUDE.md（run_audited、审计规则）
