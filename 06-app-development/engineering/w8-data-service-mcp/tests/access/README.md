# W8 tests/access

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 08 步：身份、权限、来源检查和审计规则的测试。规则测试只用内存 repository、内存 DraftStore 和固定时钟；少量集成测试读真实 fixtures JSON、写临时 SQLite。**不用真实向量检索代替权限测试**（政策角色用按问题原文查表的 PreparedPolicySearch）。

## 内容
- `support.py` — 人员和班次分配种子（从 fixtures 抄写，test_identity 会和真实 JSON 逐项核对）、构造的 `TASK-X-A01`（住户可见但任务分给别人）、固定时钟、内存仓库
- `test_identity.py` — 18 项：A1 = A01+A02、A2 = A03、B1 只有机构 B；同机构不等于分配；与第 05 步手写范围相等；family 没有范围；坏数据明确失败；真实 JSON
- `test_permissions.py` — 13 项：矩阵、两层判断、身份不能被请求或问题文字覆盖、不可见与不存在对外相同、别人的任务、跨机构
- `test_source_checks.py` — 12 项：三种转录状态、确认 / 版本 / 可见性顺序、跨住户 / 跨任务 / 跨机构、公开错误不含正文
- `test_audit.py` — 15 项：allowed / denied / failed、审计失败、权限通过后业务失败、写入故障、无敏感内容、真实 SQLite 5 项
- `test_access_boundaries.py` — 2 项：access 只导入 domain 和 ports

## 怎么用
从仓库根目录开始：
```bash
cd 06-app-development/engineering/w8-data-service-mcp
.venv/bin/python -m unittest discover -s tests/access -t . -v
```
2026-12-14 实测 60 项全部通过。临时数据库建在临时目录里，测试结束自动删除。
