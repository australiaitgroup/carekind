# carekind_w8.access

Owner: Alex（课程维护人） · Last reviewed: 14/12/2026

## 用途
第 08 步：第 09、10 步的 service 要共用的身份、权限和审计规则。从受控入口指定的 principal_id 和人员、班次分配资料算出可信身份和数据范围（AccessScope），再做两层权限判断、创建 Draft 前的来源检查和统一审计。

**这是本地教学用的可信身份注入方式，不是登录认证，也不是生产身份系统。** 这里只有纯规则：不读文件、不连数据库、不调用 W7 或 MCP；数据由 `ports.PersonnelSource`（真实实现 `adapters/json_fixtures.JsonPersonnelSource`）和各个 repository 提供。

## 内容
- `identity.py` — `build_trusted_identity`：principal_id + PersonnelFacts → TrustedIdentity；数据对不上 → IdentityConfigError，不给默认权限
- `permissions.py` — 权限矩阵 `ROLE_PERMISSIONS`；第一层 `require_role_allows` / `data_scope_for`（ACCESS_DENIED）；第二层 `require_visible`（RESOURCE_UNAVAILABLE）；`policy_role_of`
- `source_checks.py` — 三种转录状态；`check_draft_sources`：可见性 → 关联 → 版本 → 确认
- `audit.py` — `AuditRecorder`、`run_audited`（第 09 步新增：输入校验也在审计边界内，审计 ID 边执行边记）、`run_audited_read`（它的包装，行为不变）、`abandon_draft_and_reject`；第 10 步新增 `REPLAY_MARK` 和 `AuditRecorder.record_draft_replay`（同 key 同请求的重放写一行 allowed，resources 末尾带 `idempotent-replay`，表示不是第二次创建）；审计失败时的对外 / 内部错误
- `__init__.py` — 包说明

## 怎么用
说明文档：[`../../../docs/permission-matrix.md`](../../../docs/permission-matrix.md)（阅读版 `docs/8 permission-matrix.html`）。课堂演示：`.venv/bin/python -m carekind_w8.cli.access_demo identity --principal STAFF-A1`（在 W8 目录）。测试：`.venv/bin/python -m unittest discover -s tests/access -t . -v`。
