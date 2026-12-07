# corpus — 合成政策语料

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
W7 Policy RAG 练习的检索语料。全部为虚构教学资料。

## 内容
- `visiting-current.md` — 探访政策 2.0（current，family/staff）
- `visiting-retired.md` — 探访政策 1.0（retired，family/staff）
- `staff-roster.md` — 员工排班资料访问规则 1.0（current，仅 staff）

## 怎么用
- 每份文件的 YAML front matter 只有 4 个字段：`document_id`、`version`、`status`、`allowed_roles`。检索时用 `status` 过滤废止版本，用 `allowed_roles` 做权限控制。
- Owner / Last reviewed 元信息记在本 README，不写进语料文件，以免影响 front matter 结构和检索内容。
