# CLAUDE.md — W8 Data Service + MCP 课程练习

> 层级：子部门 / 功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 8 周课程练习：合成业务数据的数据层、service 和 MCP。教学用途，不是 App 代码。已完成第 01 步，只有盘点文档，还没有代码。

## 在这里通常要做的事
- 按课程步骤推进；每一步开始前先读 docs/data-inventory.md，确认哪些是已有实现，哪些是待建

## 本目录特有的规则（在根目录规则之外）
- 一次只做当前课程步骤要求的内容；不提前创建 src、tests、fixtures 或数据库
- 只用全合成数据：住户、员工、转写都必须是明显虚构的，不放真实机构、人员、住户或健康信息
- 可以只读复用 `../w7-policy-rag/` 的产物和代码，但不修改 W7 的 corpus、artifacts、runs、题库或冻结清单
- 不要从课程大纲或 PRD 推断功能已经存在；结论必须能指到代码、数据或运行记录
- Python、JSON、SQLite 是课程的教学建议，不是产品技术栈，产品技术栈以 `../adr/` 为准
- 不读取或展示 `.env` 中的密钥；调用模型前先得到用户同意

## 关键文件
- docs/data-inventory.md — 第 01 步数据盘点（现状、运行证据、缺口、待确认问题）

## 不要做
- 不要把这里的代码或数据放进 App submodule（`06-app-development/app/`）
- 不要把 W7 的运行记录说成业务审计

## 相关
- ../w7-policy-rag/CLAUDE.md
- docs/PRD.md §6.2、§6.3
