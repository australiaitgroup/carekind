# CLAUDE.md — W8 tests

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/tests/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
W8 的 unittest 测试；`fakes/` 是只供测试的内存 fake，`contracts/` 是可复用的接口契约测试，`adapters/` 是第 06 步真实存储和第 07 步 W7 连接模块的专项测试，`access/` 是第 08 步身份、权限、审计规则的测试，`services/` 是第 09 步三个只读 service 的测试，`drafts/` 是第 10 步 createProgressNoteDraft 的测试。必须在 W8 目录用 `.venv/bin/python -m unittest discover -s tests -v` 运行。

## 本目录特有的规则（在根目录规则之外）
- 只用标准库 unittest，不装 pytest
- 负例必须在临时目录里从正式 fixtures 复制后修改，不写回 `fixtures/`
- 断言要具体到文件、记录 ID、字段和原因片段，不能只断言"有错误"
- 数据校验测试只证明数据约定，不能命名或描述成权限测试；权限规则测试在 access/（第 08 步）；三个只读 service 的测试在 services/（第 09 步）；创建 Draft 的 service 测试在 drafts/（第 10 步）
- 子目录必须有 `__init__.py` 才会被 discover 收集；测试里用 `from tests.contracts …`、`from tests.fakes …` 导入（依赖在 W8 目录运行）。新增子目录后要在 `-v` 输出里确认用例确实被收集，不能只看 OK

## 关键文件
- test_validate_fixtures.py — 第 03 步校验器的正例和负例
- test_domain_contracts.py — 第 04 步数据契约（不读取 fixtures，手工构造对象；不重复第 03 步的关联测试）
- test_ports_boundaries.py — 第 05 步：接口和 fake 不依赖 MCP、SQLite、文件读写或 W7
- contracts/ — 第 05 步共用契约测试和内存 fake 的接入；第 06 步 JSON / SQLite 的接入 test_storage_adapters.py；fakes/ — 内存 fake
- access/ — 第 08 步：身份、权限、来源检查、审计规则 60 项
- services/ — 第 09 步：三个只读 service 38 项（含默认跳过的真实 W7 冒烟测试 1 项）；依赖边界测试也覆盖第 10 步的 create_draft、draft_body
- drafts/ — 第 10 步：createProgressNoteDraft 37 项
- adapters/ — 第 06 步真实存储、第 07 步 W7 连接模块的专项测试（只用临时目录；不加载真实向量模型）

## 不要做
- 不要在测试里使用真实住户或员工信息
