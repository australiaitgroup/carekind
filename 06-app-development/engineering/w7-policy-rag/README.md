# W7 Policy RAG 课程练习

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 08/12/2026

## 用途
第 7 周课程练习：用合成政策文档演示带版本和角色权限的检索（RAG）。只用于教学，不是产品功能。

## 内容
- `corpus/` — 虚构的中文政策语料（带 YAML front matter）
- `eval/` — golden cases（`golden.v1.jsonl` + 易读版 `golden.v1.md`）
- `providers/` — 模型调用脚本（目前只有 `smoke_test.py`）
- `candidates/` — 问答候选程序（`baseline.py`；第 13 步的 `rag_v1.py`：检索后作答并绑定引用）
- `rag/` — 切块（第 10 步）、本地向量化与建索引（第 11 步）、筛选后向量检索（第 12 步）、组装证据作答与引用验证（第 13 步，`answer.py`）
- `artifacts/` — 脚本生成的产物（`chunks.v2.jsonl` 等）
- `.env.example`、`requirements.txt` — 本地配置模板和依赖
- `runs/` — 运行记录（脚本生成）
- `reports/` — 根据已有运行整理的比较报告（第 15 步：`comparison.md`）

## 怎么用
- 目前有语料、golden cases、检查器、单题冒烟测试和 baseline（用法见 `providers/README.md`、`candidates/README.md`）；rag_v1 支持单题命令，也已注册到评测运行器（第 14 步首次跑 12 题：`runs/rag-v1-001`）。
