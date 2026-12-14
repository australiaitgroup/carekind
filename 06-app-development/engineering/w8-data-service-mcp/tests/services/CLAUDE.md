# CLAUDE.md — W8 tests/services

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/tests/services/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 09 步 `carekind_w8.services` 和组装入口 `wiring.py` 的测试。test_services_boundaries.py 也检查第 10 步的 create_draft、draft_body；第 10 步的其余测试在 tests/drafts/。

## 本目录特有的规则（在根目录规则之外）
- 单元测试用内存 fake（tests/fakes/）、PreparedPolicySearch 和 tests.access.support.CLOCK；集成测试只用真实 fixtures（只读）和临时目录里的 SQLite
- PreparedPolicySearch 是测试替身，不能写成真实检索证据；真实 W7 只在 test_w7_smoke.py，默认跳过（W8_RUN_W7_SMOKE=1 才运行），模型只从本机缓存离线加载一次
- 故障只用测试设施制造（fake 的 unavailable / fail_at、tests/adapters/support.install_fault、测试里构造的坏 repository），不在 src/ 里加开关
- 断言要具体到错误代码、field、审计 outcome、resource_ids；"不泄露"要比较公开内容或审计内容
- 报告测试数量以 unittest -v 的实际输出为准

## 关键文件
- support.py — 组装、审计读出、无业务写入检查
- test_minimal.py、test_resident_context.py、test_shift_tasks.py、test_policy_search.py、test_common.py、test_services_boundaries.py、test_wiring_integration.py、test_w7_smoke.py

## 不要做
- 不要修改 fixtures/ 或写入 W8 的 var/；不要安装 pytest（本项目用 unittest）
