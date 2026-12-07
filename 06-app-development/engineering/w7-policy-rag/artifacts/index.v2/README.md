# index.v2 — 语料 v2 的本地向量索引

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
第 11 步由 `rag/build_index.py` 生成的本地向量索引，第 12 步检索时读取。不手工编辑。

## 内容
- `vectors.jsonl` — 每行一个 chunk_id 和它的 384 维向量（L2 归一化）
- `chunks.jsonl` — 参与建索引的 5 条完整 chunk（原文、原政策 path 和全部元数据），按 chunk_id 与向量对应
- `manifest.json` — 模型 ID 和 commit、维度、编码参数、耗时、输入 / 代码 / 输出哈希、向量数量

本说明文件和 `CLAUDE.md`、`AGENTS.md` 是建索引后补的目录说明，不在 manifest 的哈希范围内。

## 怎么用
- 读取前核对 `manifest.json` 中的输出哈希；问题向量要用 `rag/embed.py` 的 `encode_queries` 生成，见 `rag/README.md`。
