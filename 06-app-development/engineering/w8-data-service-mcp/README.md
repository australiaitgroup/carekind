# W8 Data Service + MCP 课程练习

Owner: {{TBD: W8 课程练习 Owner}} · Status: Draft · Last reviewed: 12/12/2026

## 用途
第 8 周课程练习。目标是在 W7 政策检索的基础上，为合成的住户、班次、转写、草稿和审计数据设计并实现一个只用于教学的数据层和 service，再通过 MCP 暴露给 AI 使用。只用于教学，不是产品功能，也不进入 App submodule。

## 本步完成范围（第 01 步：盘点实际工程与数据来源）
- 只读调查 W7 工程、App submodule 和相关设计文档，整理成 [`docs/data-inventory.md`](docs/data-inventory.md)
- 没有实现数据层、service 或 MCP；没有创建 src、tests、fixtures 或数据库；没有调用模型或安装依赖

## 内容
- `docs/` — 课程文档
  - `docs/data-inventory.md`：数据盘点，包括数据总览表、每类数据的详细说明、两条数据链，以及复用和待建清单

## 怎么用
- 建议先读 `docs/data-inventory.md` 的 §2 数据总览表和 §4.1 政策数据链
- 下一步（第 02 步）：确认运行环境和实现边界。需要先回答 data-inventory.md §5.5 列出的问题，例如 W7 切块文件名不一致怎么处理、用哪个 Python 环境、"Task"和"当前已确认转写"指什么
