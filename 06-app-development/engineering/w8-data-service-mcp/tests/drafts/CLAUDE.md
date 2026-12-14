# CLAUDE.md — W8 tests/drafts

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/tests/drafts/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 10 步 `carekind_w8.services.create_draft`、`draft_body` 和 `wiring.build_draft_session` 的测试。

## 本目录特有的规则（在根目录规则之外）
- 单元测试用内存 fake（tests/fakes/）和 tests.access.support.CLOCK；集成测试只用真实 fixtures（只读）、临时目录里的 fixtures 副本和临时 SQLite
- 故障只用测试设施制造（InMemoryDraftStore 的 fail_at、repository 的 unavailable、tests/adapters/support.install_fault、HookedStore），不在 src/ 里加开关
- 失败场景都要断言"本次没有新增业务记录"（Draft、版本、防重复提交记录），再断言审计 outcome、error_code、resources
- 竞争测试只针对 SQLite 里的防重复提交记录；不能写成解决了转录被实时修改的并发问题（JSON 是固定快照）
- 不加载 W7 或任何模型；报告测试数量以 unittest -v 的实际输出为准

## 关键文件
- support.py、sqlite_race.py
- test_minimal.py、test_idempotency.py、test_sources.py、test_body.py、test_failures.py、test_sqlite_integration.py

## 不要做
- 不要修改 fixtures/ 或写入 W8 的 var/；不要安装 pytest（本项目用 unittest）
