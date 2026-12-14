# carekind_w8.domain

Owner: Alex（课程维护人） · Last reviewed: 13/12/2026

## 用途
第 04 步：四个业务功能（读取住户上下文、读取班次任务、搜索政策片段、创建待审核 Draft）的**调用约定**：交给它什么、返回什么、失败时用哪个错误代码。只用标准库，和 MCP、数据库、W7 都没有关系。

**业务功能尚未实现**：这里没有读取数据、权限判断、转录确认判断或 Draft 保存。

## 内容
- `models.py` — 可信身份（Principal/Scope）、四个功能的输入和输出、政策片段和来源引用、Draft 创建结果、输入校验入口（`parse_*`）、转成 JSON 的函数
- `errors.py` — 七个错误代码、每个代码的对外说明和后续处理、`ContractError`
- `__init__.py` — 包说明

## 怎么用
说明文档：[`../../../docs/contracts.md`](../../../docs/contracts.md)（阅读版 `docs/4 contracts.html`）。测试：从仓库根目录 `cd 06-app-development/engineering/w8-data-service-mcp`，再运行 `.venv/bin/python -m unittest tests.test_domain_contracts -v`。
