# CLAUDE.md — W8 tests/access

> 层级：功能区 · 路径：`06-app-development/engineering/w8-data-service-mcp/tests/access/` · 上级上下文：[`../CLAUDE.md`](../CLAUDE.md)（根目录规则见 `AGENTS.md`）
> 本文件给 AI 看；给人看的说明在同目录的 `README.md`。

## 这里是什么
第 08 步 `carekind_w8.access` 的测试：身份和范围、权限矩阵和两层判断、来源检查、审计规则、依赖边界。

## 本目录特有的规则（在根目录规则之外）
- 规则测试用内存 fake（tests/fakes/）和 support.CLOCK 固定时钟；集成测试只用真实 fixtures（只读）和临时目录里的 SQLite
- 不用真实向量检索或 W7 当作权限证据；政策角色只用 PreparedPolicySearch
- support.py 的人员种子必须和 fixtures 一致（test_identity 的 RealJsonIdentityTest 会核对）；需要 fixtures 里没有的组合时在测试里构造（例如 TASK-X-A01），不改 fixtures
- 断言要具体到错误代码、field、公开 dict、审计 outcome；"不泄露"要比较公开内容，不只断言抛错
- 这里没有完整的 service：test_audit 的 stage_draft 只为检查审计和回滚顺序，不能写成"创建 Draft 已实现"

## 关键文件
- support.py — 种子、构造数据、固定时钟
- test_identity.py、test_permissions.py、test_source_checks.py、test_audit.py、test_access_boundaries.py

## 不要做
- 不要修改 fixtures/ 或写入 W8 的 var/
