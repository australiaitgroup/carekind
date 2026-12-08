# CLAUDE.md — index.v2

> 层级：功能区 · 路径：`06-app-development/engineering/w7-policy-rag/artifacts/index.v2/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
语料 v2 的本地向量索引（5 个向量），由 `python3 -m rag.build_index` 生成。

## 本目录特有的规则（在根目录规则之外）
- 三份数据文件（vectors.jsonl、chunks.jsonl、manifest.json）只由脚本生成，不手工编辑；要改就重建到新目录
- 使用前核对 manifest 里的输出哈希；查询向量必须用同一份 `rag/embedding_config.v2.json` 和 `rag/embed.py` 生成
- 检索时按 chunks.jsonl 里的 status、allowed_roles 过滤（retired 和员工专用块都在索引里）

## 不要做
- 不要把说明文件当成索引数据读取；它们不在 manifest 哈希范围内
