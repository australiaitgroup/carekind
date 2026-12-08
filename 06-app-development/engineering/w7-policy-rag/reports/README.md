# reports — 对比与评分报告

Owner: {{TBD: 课程练习 Owner}} · Status: Draft · Last reviewed: 07/12/2026

## 用途
W7 练习中根据已有运行结果整理的比较报告，供课堂核对和人工评分使用。报告不重跑问答、不调用模型。

## 内容
- `comparison.md` — 第 15 步：baseline-v2-001 与 rag-v1-001 的条件核对、自动检查、回答对照（CK-03、CK-11）、耗时、token 用量、人工评分表（待评）、RAGAS 状态（pending）和验收状态

## 怎么用
- 课堂上先打开 `comparison.md` 的"表 3 逐题配对总览"，再看 §4 的回答对照。
- 人工评分在 §7 的表里填写（0 / 1 / 2 分 + 理由，规则见 `../eval/rubric.md`）。补完评分、确认门槛后，再按 `../eval/acceptance.md` 判定整体验收。
- 报告里的数字都来自 `../runs/<run-id>/` 的 manifest、traces 和 summary；有疑问以原始运行记录为准。
