# CLAUDE.md — eval

> 层级：功能区 · 路径：`06-app-development/engineering/w7-policy-rag/eval/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W7 RAG 练习的 golden cases（`golden.v1.jsonl` 与 `golden.v1.md` 是同一组 12 题），以及问答契约、自动检查和人工评分 / 验收规则。

## 本目录特有的规则（在根目录规则之外）
- 字段：id、category、question、role、expected_behavior（answer / no_answer）、expected_answer、expected_sources（path、document_id、version、quote）
- `role` 以应用传入的身份为准，不因问题内容改变
- `quote` 必须逐字出现在 `../corpus/` 对应文件正文中，且该文件 status 为 current、allowed_roles 包含该题 role
- no_answer 的题目 `expected_sources` 为空；不引用员工专用文件作为给家属的依据
- 两个文件必须一致；已发布版本不改，改题出 v2
- `frozen.v1.json` 冻结后不改；条件变了出 frozen.v2；"冻结时记录"的哈希不能说成运行当时已核验；没记录的模型参数写 unknown，不猜
- `golden.v1.json` 不是本工具生成的文件（多个 JSON 对象拼接，整体不是合法 JSON），题库以 `golden.v1.jsonl` 为准
- 问答程序只能拿到 `contract.QaInput`（question、role）；不能把 expected_* 传给它
- 权限以语料文件 front matter 的 allowed_roles 为准，不信任输出里自报的元数据；越权资料进入上下文即使拒答也判失败
- 引用能找到原文只说明可核对；说法是否被支持由人工按 rubric.md 评分
- 改 checks.py 后运行 `python3 -m unittest -v test_checks`
- 改 run.py / report.py 后在课程目录运行 `python3 -B -m unittest -v eval.test_run`；`eval.run` 会真实调用 API，未经用户同意不要运行
- 运行器的候选注册在 run.py 的 `CANDIDATE_FILES` / `CANDIDATE_PROMPTS`；rag_v1 的 `--index`、`--as-of`、`--top-k` 必须显式给出，不给默认值；改 run.py 后在 README 的运行器变更记录里登记新哈希和原因，不改 frozen.v2.json
- 运行器只把 question、role 交给候选；单题异常记为调用错误（不跑检查、单独计数），不当成拒答或通过；人工评分标"待评"，门槛确认前不宣布整轮通过

## 关键文件
- contract.py — QaInput / QaOutput / Source / RetrievedContext / GoldenCase
- checks.py — `run_checks(case, raw_output, corpus) -> list[CheckResult]`：格式失败时其余四项记为 unverified；无超过 40 行的函数
- rubric.md、acceptance.md — 人工评分与硬性失败项
- frozen.v1.json — 比较条件清单 v1（语料 v1，基线 runs/baseline-001），保留作历史
- frozen.v2.json — 比较条件清单 v2（语料 v2，基线 runs/baseline-v2-001），当前比较起点
- run.py — `load_dataset`（校验 JSONL、重复题号）、`select_cases`、`run_case`、`check_candidate_options`、`make_answer_fn`、`build_manifest`、`check_hashes_after_run`、`main`；report.py — `summarize`、`render_report`

## 不要做
- 不要在这里放评分结果或运行输出（放 ../runs/）
- 不要为了让题目有答案而修改 corpus
