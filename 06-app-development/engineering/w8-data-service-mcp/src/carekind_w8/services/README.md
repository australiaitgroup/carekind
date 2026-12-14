# carekind_w8.services

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 09 步：三个只读 service；第 10 步：createProgressNoteDraft。把第 06、07 步的取数（JSON、W7 检索）和第 08 步的规则（可信身份、权限、审计）组织成一次完整的调用：校验 → 授权 → 取数 → 整理 → 审计 → 返回。**住户和任务数据只读，SQLite 审计会增加**。第 10 步的 createProgressNoteDraft 是第一个会写数据的 service：根据一份已确认的转录版本创建待人工审核的本地教学草稿（不确认、不发布），先判断能不能创建，再把草稿、版本、防重复提交记录和成功审计一起保存。还没有 MCP。

service 只依赖 `domain`、`ports`、`access`：构造时注入接口（repository、检索接口、DraftStore、AuditRecorder、Clock），自己不读 JSON、不运行 SQL、不导入 W7 或 MCP。具体实现只在 `../wiring.py`（组装入口）里创建。

## 内容
- `resident_context.py` — `ResidentContextService.get_resident_context`：只返回 resident_id、display_name、room、daily_preferences
- `shift_tasks.py` — `ShiftTasksService.get_shift_tasks`：先确认班次可见，再取本人的任务；没有任务是成功的空列表
- `policy_search.py` — `PolicySearchService.search_policy`：角色只来自 `policy_role_of`；空结果是成功；不生成回答
- `responses.py` — `respond`：把一次调用包成第 04 步的 success / error 响应
- `create_draft.py` — 第 10 步 `CreateDraftService.create_progress_note_draft`：输入与角色 → 防重复提交判断 → 读来源并检查 → 生成正文 → 四类记录一起提交；处理重放、冲突和提交时的 key 竞争
- `draft_body.py` — 第 10 步固定模板正文 `render_draft_body` 和原文哈希 `transcript_text_sha256`（不调用模型）
- `__init__.py` — 包说明

## 怎么用
说明文档：[`../../../docs/read-services.md`](../../../docs/read-services.md)（阅读版 `docs/9 read-services.html`）。课堂演示（在 W8 目录）：`.venv/bin/python -m carekind_w8.cli.direct_demo call --principal STAFF-A1 --use-case getResidentContext --request '{"resident_id": "RES-A01"}' --run-dir var/direct-demo-01`。测试：`.venv/bin/python -m unittest discover -s tests/services -t . -v`。

第 10 步说明：[`../../../docs/create-draft-service.md`](../../../docs/create-draft-service.md)（阅读版 `docs/10 create-draft-service.html`）；演示 `.venv/bin/python -m carekind_w8.cli.draft_demo`（完整命令见 W8 README「运行第 10 步」）；测试 `.venv/bin/python -m unittest discover -s tests/drafts -t . -v`。
