# CLAUDE.md — carekind_w8 包

> 层级：功能模块 · 路径：`06-app-development/engineering/w8-data-service-mcp/src/carekind_w8/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W8 的 Python 包。命令行入口 `cli/doctor.py`（第 02 步）、`cli/validate_fixtures.py`（第 03 步），数据契约 `domain/`（第 04 步），数据访问接口 `ports/`（第 05 步），以及 JSON / SQLite 真实实现 `adapters/` 和课堂演示 `cli/storage_demo.py`（第 06 步），W7 政策检索连接模块 `adapters/w7_*.py` 和演示 `cli/policy_demo.py`（第 07 步），共用的身份、权限、审计规则 `access/` 和演示 `cli/access_demo.py`（第 08 步），三个只读 service `services/`、组装入口 `wiring.py` 和演示 `cli/direct_demo.py`（第 09 步），创建待人工审核 Draft 的 service `services/create_draft.py`、`draft_body.py`、`wiring.build_draft_session` 和演示 `cli/draft_demo.py`（第 10 步）。

## 本目录特有的规则（在根目录规则之外）
- 资源路径从 `Path(__file__).resolve()` 推算，不依赖当前目录
- 导入 W7 只通过 `adapters/w7_loader.py`，其他模块不直接改 `sys.path`、不 import rag / eval
- 一次只加当前课程步骤需要的模块

## 关键文件
- cli/ — 命令行入口
- domain/ — 四个用例的输入输出、Principal/Scope、错误代码；只用标准库
- ports/ — 数据访问接口（typing.Protocol）和与存储无关的记录类型；内存 fake 在 tests/fakes/
- adapters/ — 第 06 步：读 fixtures JSON、写 SQLite 的真实实现；第 07 步：W7 政策检索连接模块；第 08 步：JsonPersonnelSource
- access/ — 第 08 步：可信身份、权限矩阵、来源检查、审计规则（纯规则，只导入 domain 和 ports）；第 09 步新增 run_audited
- services/ — 第 09 步：三个只读 service；第 10 步：createProgressNoteDraft（只导入标准库、domain、ports、access）
- wiring.py — 第 09 步组装入口：只有这里创建 adapters 的具体对象并注入 service；导入它不加载模型；第 10 步 build_draft_session 不创建 W7

## 不要做
- 不要提前创建 MCP server
- 依赖方向只能是外层 → ports → domain：domain 不导入 ports、adapters 或 cli；ports 不导入 adapters、cli、MCP、sqlite3、json 或 W7；adapters 只导入标准库、domain、ports（W7 由 w7_loader 在运行时导入）；access 只导入标准库、domain、ports，不导入 adapters、cli、sqlite3、json；services 只导入标准库、domain、ports、access；只有 wiring.py 和 cli 同时导入 adapters 和 services

## 相关
- ../../docs/scope-and-decisions.md
