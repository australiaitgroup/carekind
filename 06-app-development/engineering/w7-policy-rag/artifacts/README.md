# artifacts — 生成产物

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
由脚本生成的中间产物，不手工编辑。后续向量化和索引读取这里的切块结果。

## 内容
- `chunks.v2.jsonl` — `rag/chunk.py` 用 `rag/chunk_config.v2.json` 对语料 v2 切出的 5 个 chunk（每行一块）
- `chunks.v2.manifest.json` — 实际参数、配置和切块程序哈希、输入政策路径和哈希、每份政策的块数
- `index.v2/` — 第 11 步的本地向量索引：`vectors.jsonl`（chunk_id + 384 维向量）、`chunks.jsonl`（5 条完整 chunk）、`manifest.json`（模型和 commit、编码参数、耗时、全部输入/代码/输出哈希）

## 怎么用
- 重新生成请写到新路径（脚本不覆盖已有文件），见 `rag/README.md`。
