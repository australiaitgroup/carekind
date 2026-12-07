# candidates — 问答候选程序

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
W7 练习的问答程序候选。输入只有 question 和 role，输出符合 `eval/contract.py` 的 QaOutput。

## 内容
- `baseline.py` — baseline：在该角色可读、status 为 current 的政策里，按问题与正文共有的相邻两字词组数选一份（同分按路径排序，0 分直接拒答），再让 DeepSeek 只根据这份原文作答；来源由程序填写，引用原句逐字核对
- `test_baseline.py` — 离线测试（不调用 API）
- `rag_v1.py` — RAG 候选：先按角色 / 状态 / 生效日期筛选并做向量检索（`rag/retrieve.py`），只把选中的块编号为 E1、E2……交给 DeepSeek，再核对引用并按证据映射填写来源（`rag/answer.py`）；离线测试在 `rag/test_answer.py`

## 怎么用
在课程目录（`w7-policy-rag/`）运行，配置沿用 `.env`（见 `providers/README.md`）：
```bash
python3 -m candidates.baseline --question "家属探访需要提前多久预约？" --role family --run-id baseline-demo-001
python3 -m unittest -v candidates.test_baseline
```
- 结果写到 `runs/<run-id>/`：`candidates.json`（候选、得分、选择理由）、`request.json`、`response.json`、`qa_output.json`；失败时写 `error.json`。
- 运行目录已存在就停止；换一个 run-id 重跑。

### rag_v1（第 13 步，单题）
```bash
python3 -m candidates.rag_v1 --question "家属探访需要提前多久预约？" --role family \
  --as-of 2026-12-07 --top-k 3 --run-id rag-answer-demo-001
```
- 结果写到 `runs/<run-id>/`：`retrieval.json`、`evidence_map.json`、`request.json`、`response.json`、`trace.json`（运行配置、证据编号 → chunk_id、引用绑定和原句在原文件中的位置）、`qa_output.json`；出错时写 `error.json`（stage 为 retrieval / api / format / citation），已经写下的记录保留。
- 检索没有可用块时不调用模型，直接返回“无法根据现有资料确认。”，sources 和 retrieved_contexts 都是空列表，原因写在 `trace.json`。
- `--index` 默认 `artifacts/index.v2`。已注册到 `eval/run.py`（第 14 步），批量评测时 `--index`、`--as-of`、`--top-k` 由运行器显式传入 `RunConfig`。
- 拒答分程序确认（无候选）和模型判断（证据不足）两种，记在 `trace.json` 的 `refusal`，见 `rag/README.md`。
