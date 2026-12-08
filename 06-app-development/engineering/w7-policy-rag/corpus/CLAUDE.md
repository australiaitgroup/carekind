# CLAUDE.md — corpus

> 层级：功能区 · 路径：`06-app-development/engineering/w7-policy-rag/corpus/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W7 RAG 练习的合成中文政策语料。

## 本目录特有的规则（在根目录规则之外）
- 每份语料开头 YAML front matter 只放 `document_id`、`version`（字符串）、`status`（current / retired）、`allowed_roles`
- 正文可按主题分节，每节保持简短
- 只写虚构内容，不写真实人员、机构或内部信息
- 同一 `document_id` 的新旧版本都保留，用 `status` 区分，不要删除 retired 版本

## 关键文件
- visiting-current.md / visiting-retired.md / staff-roster.md

## 不要做
- 不要在 front matter 里加 Owner 等额外字段（元信息记在 README）
