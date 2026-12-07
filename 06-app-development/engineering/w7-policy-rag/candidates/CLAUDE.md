# CLAUDE.md — candidates

> 层级：功能模块 · 路径：`06-app-development/engineering/w7-policy-rag/candidates/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W7 问答候选程序。每个候选提供 `answer_question(QaInput) -> QaOutput`（契约见 `../eval/contract.py`）。`baseline.py`：二字词组选一份政策；`rag_v1.py`：rag/ 的检索 + 证据作答。

## 本目录特有的规则（在根目录规则之外）
- 只接收 question 和 role；不读取 golden cases 的 expected_*
- 先按 role 和 status 过滤语料，再选资料；越权或 retired 的资料不能进入模型上下文
- retrieved_contexts、sources 的 path / document_id / version 由程序按实际发送的资料填写；引用原句必须逐字出现在发送的原文里
- 模型输出缺字段、引用核对失败、API 调用失败都抛错（baseline：`BaselineError`；rag_v1：`AnswerError`，带 stage），不返回伪造回答；rag_v1 出错时先写 error.json
- rag_v1 的索引路径、as_of、top_k 是运行配置（`RunConfig`），不是问答输入；API 调用复用 baseline 的 `call_model`
- 配置复用 `providers/smoke_test.load_settings`，语料复用 `eval/checks.load_corpus`
- 运行记录写到 `../runs/<run-id>/`，不覆盖、不保存密钥或请求头
- 改代码后运行 `python3 -m unittest -v candidates.test_baseline rag.test_answer`（课程目录下）

## 关键函数（大函数登记）
- `select_policy(qa_input, corpus) -> (PolicyDoc | None, dict)` — 二字词组重叠选一份；同分按路径；最高分 0 或无候选返回 None
- `parse_model_answer(content, context) -> QaOutput` — 校验模型 JSON（answer / no_answer / quotes）；拒答不附来源；作答必须有可核对的引用
- `answer_question(qa_input, record=None) -> QaOutput` — 串起选择、请求、调用、解析；0 分不调用模型
- `rag_v1.answer_question(qa_input, record=None, config=None, client=None) -> QaOutput` — 读索引 → 检索 → `rag.answer.answer_from_retrieval`；出错经 `with_error_record` 写 error.json 后抛出

## 测试与验收
- 必须覆盖：role / status 过滤、同分规则、0 分不调用模型、引用核对失败、缺字段、非 JSON
- 验收按 `../eval/acceptance.md`

## 不要做
- 不要在这里实现批量评测，也不要在 candidates/ 里另写检索或引用核对逻辑（用 rag/）；rag_v1 已在 eval/run.py 注册，运行配置由运行器显式传入
