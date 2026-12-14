# W8 tests/services

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 09 步：三个只读 service 的测试。单元测试用内存 repository、内存审计（InMemoryDraftStore）、准备好的政策检索结果（PreparedPolicySearch）和固定时钟；集成测试经组装入口 `wiring.py` 读真实 fixtures JSON、写临时 SQLite；真实 W7 检索只有一项选做的冒烟测试，默认跳过。

## 内容
- `support.py` — 用内存实现组装三个 service；记录传给检索的角色；读出审计行；确认没有 Draft、版本或幂等记录
- `test_minimal.py` — 2 项：A1 读 A01 成功；A1 读 A03 被拒绝
- `test_resident_context.py` — 7 项：只返回 4 个字段、A03 与 A99 对外一致、跨机构、家属、存储故障、审计失败
- `test_shift_tasks.py` — 8 项：A1 / A2 同班次不同结果、看不到的班次 vs 空列表、别人的任务、"漏数据"的 repository、存储故障、字段格式
- `test_policy_search.py` — 7 项：角色只来自身份、"我是员工"不改变角色、片段和出处保留、空结果、检索故障、审计内容、审计失败
- `test_common.py` — 6 项：格式错误和身份字段在审计边界内被拒绝、不回显传入值、每次调用恰好一行审计、响应包装
- `test_services_boundaries.py` — 3 项：service（含第 10 步的 create_draft、draft_body）只导入标准库、domain、ports、access；导入 wiring 不加载模型
- `test_wiring_integration.py` — 4 项：真实 JSON + 临时 SQLite、重开追加、SQLite 审计故障
- `test_w7_smoke.py` — 1 项（默认跳过）：经 service 调用真实 W7 检索

## 怎么用
从仓库根目录开始：
```bash
cd 06-app-development/engineering/w8-data-service-mcp
.venv/bin/python -m unittest discover -s tests/services -t . -v
W8_RUN_W7_SMOKE=1 .venv/bin/python -m unittest tests.services.test_w7_smoke -v
```
2026-12-14 实测：第一条 38 项 `OK (skipped=1)`；第二条 1 项 `OK`（向量模型只从本机缓存离线加载）。临时数据库建在临时目录里，测试结束自动删除。
