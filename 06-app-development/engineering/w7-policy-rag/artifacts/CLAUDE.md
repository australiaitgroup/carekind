# CLAUDE.md — artifacts

> 层级：功能区 · 路径：`06-app-development/engineering/w7-policy-rag/artifacts/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
脚本生成的产物。当前正式切块结果是 `chunks.v2.jsonl`（语料 v2），向量索引是 `index.v2/`。

## 本目录特有的规则（在根目录规则之外）
- 只由脚本生成，不手工编辑、不覆盖；每个产物配一份 `.manifest.json`
- 使用前先核对 manifest 里的输入哈希与 `eval/frozen.v2.json` 一致
- 只来自虚构教学语料；不放密钥或任何真实数据

## 不要做
- 不要删除或改写已有产物来"修正"结果；改参数就生成新文件
