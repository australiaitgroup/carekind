# W8 tests/drafts

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 10 步：createProgressNoteDraft service 的测试。多数测试用内存 repository、InMemoryDraftStore（同时是 DraftStore 和审计，可用 `fail_at` 注入一次写入故障）和固定时钟；真实 fixtures JSON + 临时 SQLite 的集成测试覆盖新进程读回、重启后重放、真实故障回滚，以及两个连接、两个进程同时提交同一个 key。不加载任何模型。

## 内容
- `support.py` — 用内存实现组装 service；请求样例；数四类业务记录、读审计行；`HookedStore` 在查完 key 后插入另一次提交（制造竞争）
- `sqlite_race.py` — 真实 SQLite 的竞争设施：每个参与者用自己的 SqliteDraftStore，查完 key 后在 barrier 等齐再提交（线程版和 spawn 子进程版）
- `test_minimal.py` — 2 项：STAFF-A1 依据 TR-A01 v1 创建成功；TR-A02 未确认被拒绝
- `test_idempotency.py` — 7 项：重放、重放不重读来源、同 key 不同内容冲突、冲突不透露来源、主体隔离、提交时 key 被占用 → 重放 / 冲突
- `test_sources.py` — 8 项：需要重新确认、旧版本、看不到、对不上、家属、伪造字段、布尔版本号、不是对象的请求
- `test_body.py` — 6 项：模板逐行、哈希可重新计算、哈希不是指纹、模板不含任务标题和住户资料、确定性、来源对不上拒绝生成
- `test_failures.py` — 6 项：每个写入点失败都不留记录、仓库故障、拒绝审计写不进去、已有草稿不受影响、重放审计写不进去、编号不复用
- `test_sqlite_integration.py` — 8 项：新进程读回、重启后重放和冲突、触发器故障、已有草稿不受影响、两个连接 / 两个进程竞争

## 怎么用
从仓库根目录开始：
```bash
cd 06-app-development/engineering/w8-data-service-mcp
.venv/bin/python -m unittest discover -s tests/drafts -t . -v
```
2026-12-14 实测：37 项 `OK`。临时数据库和 fixtures 副本建在临时目录里，测试结束自动删除；不写 `fixtures/` 或 `var/`。
