# eval — Golden Cases

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
W7 Policy RAG 练习的人工标注评测题（golden cases），供老师和学生对照。

## 内容
- `golden.v1.jsonl` — 12 题，每行一条 JSON（机器读取）
- `golden.v1.md` — 同一组题的易读版本
- `contract.py` — 问答程序的输入输出契约（输入只有 question、role）
- `checks.py` — 五项自动检查：格式、引用、拒答、检索、权限
- `test_checks.py` — 用手写样例验证检查器
- `run.py` — 评测运行器：逐题调用候选程序，结果写到 `../runs/<run-id>/`（manifest.json、traces.jsonl、summary.json、report.md）
- `report.py` — 汇总和生成 report.md
- `test_run.py` — 运行器的离线测试
- `rubric.md` — 人工评分规则（0 / 1 / 2 分）
- `acceptance.md` — 验收标准和硬性失败项
- `frozen.v1.json` — 比较条件清单 v1：语料 v1 + `runs/baseline-001`（保留作历史）
- `frozen.v2.json` — 比较条件清单 v2：语料 v2 + `runs/baseline-v2-001`，**当前的比较起点**

## 怎么用
- 四类各 3 题：正常作答、旧版陷阱、权限边界、证据不足；`role` 固定为 `family`。
- 两个文件必须保持一致；改题时两份一起改，并升版本号（v2），不要改动已发布的 v1。
- 验证检查器：在本目录运行 `python3 -m unittest -v test_checks`（只用标准库，不调用 API）。
- 运行评测（课程目录下）：`python3 -B -m eval.run --candidate baseline --dataset eval/golden.v1.jsonl [--case-id CK-01] --run-id <run-id>`；会调用 API。
- rag_v1 必须显式给出检索配置：`python3 -B -m eval.run --candidate rag_v1 --dataset eval/golden.v1.jsonl --index artifacts/index.v2 --as-of 2026-12-07 --top-k 3 --run-id <run-id>`；baseline 不接受这三个参数。
- `manifest.json` 记录候选运行配置（rag_v1 的索引、索引三个文件的哈希、as_of、top_k）、模型配置和系统提示词、固定条件（语料、契约、检查器、评分和验收规则）、候选代码和运行器的哈希，以及运行器相对 `frozen.v2.json` 的变化；跑完后重新计算这些哈希，写到 `hash_check.json`。
- 运行器离线测试（课程目录下）：`python3 -B -m unittest -v eval.test_run`。

## 怎么和 baseline 比较
当前比较起点是 `frozen.v2.json`（语料 v2）。v1 和 v2 的差别只有 `corpus/visiting-current.md`，见 `frozen.v2.json` 的 `compared_to_v1`。

`frozen.v1.json` 登记了比较条件（`fixed_conditions`：三份政策、题库、契约、检查器、评分和验收规则的 SHA-256，以及模型、系统提示词）和基线结果（`baseline_snapshot`：`baseline-001` 的运行文件哈希和当时状态）。
- 改检索后，用同一套资料、题库、检查规则和模型设置重跑，保存到**新的运行编号**；先用 `shasum -a 256 <文件>` 核对 `fixed_conditions` 里的哈希没有变化。
- 资料或题库变了，就另建版本（例如 `golden.v2.jsonl`、`frozen.v2.json`），不改 v1；需要直接比较时，用新版本把 baseline 和新方案都重跑一遍。
- `hash_status` 为"冻结时记录"的哈希是冻结时算的，不是运行当时核验的；模型参数标 `unknown` 的，运行记录里没有取值。
- baseline-001 的人工评分仍是"待评"，整轮验收"未判定"；补评后另行记录，不改 `frozen.v1.json`。

## 运行器变更记录（相对 frozen.v2.json）
`frozen.v2.json` 保留为原 v2 基线（baseline-v2-001）的历史清单，不改。之后运行器的变化在这里登记；每次运行的 `manifest.json` 里 `runner_changes_since_frozen_v2` 会自动列出实际哈希差异。

| 日期 | 文件 | frozen.v2 中的哈希 | 新哈希 | 变更原因 |
|---|---|---|---|---|
| 07/12/2026 | `eval/run.py` | `b7a18740…a393e` | `576abf08…31414` | 第 14 步：注册 rag_v1；增加 `--index`、`--as-of`、`--top-k`（只用于 rag_v1，必须显式给出）并传入 `RunConfig`；manifest 增加运行配置、模型配置、提示词和代码哈希；跑完后核对哈希写 `hash_check.json`。逐题流程、检查和汇总逻辑不变 |

`eval/report.py`、`providers/smoke_test.py` 与 frozen.v2 一致。首个使用新运行器的评测：`runs/rag-v1-001`。
