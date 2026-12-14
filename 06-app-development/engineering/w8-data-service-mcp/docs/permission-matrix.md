# W8 第 08 步：共用的权限和审计规则

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 14/12/2026

> 本步从**受控入口指定的 principal_id** 出发，读取真实的人员资料和班次分配，算出可信身份（Principal）、角色允许的操作和数据范围（AccessScope），再加上统一的对象检查、来源检查和审计规则，供第 09、10 步的 service 复用。
> **这是本地教学用的可信身份注入方式，不代表已经实现登录认证或生产身份系统。** principal_id 只能来自老师的启动参数或受控配置（演示里的 `--principal`），普通业务请求不能提交 principal_id、role、organisation_id 或范围。
> 本步**没有**实现三个只读 service（第 09 步）、完整的创建 Draft service（第 10 步）、MCP。
> 网页阅读版：[`8 permission-matrix.html`](8%20permission-matrix.html)。

## 1. 从 principal_id 到审计记录

```
受控入口指定 principal_id（--principal STAFF-A1）
  → 读取人员和班次分配（principals.json、shifts.json、residents.json；第 06 步的同一份固定快照）
    → 建立 Principal（role、organisation_id 都来自 principals.json）
      → 角色允许哪些操作（权限矩阵，§3）         ── 不允许 → ACCESS_DENIED
        → 计算 AccessScope（班次 × 分配给本人的住户，§2）
          → 检查具体对象和条件（可见性、关联、版本、确认）── 不可见 → RESOURCE_UNAVAILABLE
            → 记录审计（allowed / denied / failed，§6）
```

**和第 05、06 步的变化**：第 05 步的契约测试和第 06 步的 `storage_demo.py` 里，AccessScope 是**手写**的常量（`SCOPE_STAFF_A1 = …`），代表"service 已经算好的范围"。本步第一次**从数据算出来**：`tests/access/test_identity.py` 证明算出来的范围和第 05 步手写的三个范围完全相等。

## 2. 身份、角色、机构、范围的定义

| 名词 | 定义 | 来自哪里 |
|---|---|---|
| 身份 principal_id | 这次调用"是谁" | 只能来自受控入口（启动参数或受控配置），不来自请求 |
| 角色 role | staff 或 family | principals.json 的 role |
| 机构 organisation_id | 这个人属于哪个机构 | principals.json 的 organisation_id |
| 数据范围 AccessScope | staff 能看哪些住户、任务和转录 | principals.json 的 assigned_shift_ids × shifts.json 里分给本人的 assignments |
| 政策角色 policy_role | 搜政策时用哪个角色筛选 | `policy_role_for(Principal)`，问题文字改变不了 |

**范围怎样算出来（STAFF-A1）**：

1. principals.json：`STAFF-A1` 是 staff，机构 `ORG-A`，`assigned_shift_ids = ["SHIFT-A-AM"]`。
2. shifts.json：`SHIFT-A-AM` 属于 `ORG-A`；它的 `assignments` 里给 `STAFF-A1` 的是 `["RES-A01", "RES-A02"]`，给 `STAFF-A2` 的是 `["RES-A03"]`。
3. residents.json：`RES-A01`、`RES-A02` 都存在，都属于 `ORG-A`。
4. 结果：`AccessScope(ORG-A, STAFF-A1, [SHIFT-A-AM → RES-A01, RES-A02])`。`RES-A03` 同机构、同班次，但**不是分给 STAFF-A1 的**，所以不在范围里。

STAFF-A2 同理得到 `SHIFT-A-AM → RES-A03`；STAFF-B1 得到 `ORG-B` 的 `SHIFT-B-AM → RES-B01`。

**两边必须互相对应，否则入口失败（IdentityConfigError），不给任何默认权限，也不"尽量算出一部分"**：

- principal_id 格式不对，或 principals.json 里没有 → "身份不存在，不给任何默认权限"；
- assigned_shift_ids 里的班次不存在、属于别的机构、在 shifts.json 里没有给本人的分配；
- shifts.json 给本人分配了住户，但 principals.json 没列这个班次；
- 分配的住户不存在、属于别的机构、重复。

family（`FAMILY-A01`）：只核对 related_resident_ids（`RES-A01`）存在且同机构；**没有 AccessScope**，related_resident_ids 本课不授予任何读取权限。

## 3. 权限矩阵

| 操作（用例） | staff | family | 对象还要满足 |
|---|---|---|---|
| getResidentContext 读住户 | ✅ | ❌ ACCESS_DENIED | 住户在本人分配的范围里（同机构 + 分给本人） |
| getShiftTasks 读任务 | ✅ | ❌ ACCESS_DENIED | 任务的机构、班次、住户、assigned_staff_id 都对得上本人 |
| searchPolicy 搜政策 | ✅（staff 政策） | ✅（family 政策） | W7 按 policy_role 筛选片段 |
| createProgressNoteDraft 创建待审核草稿 | ✅（条件满足时） | ❌ ACCESS_DENIED | 来源可见、互相对应、版本一致、当前版本已确认（§5） |

矩阵只定义在 `src/carekind_w8/access/permissions.py` 的 `ROLE_PERMISSIONS` 一处。

## 4. 两层判断：ACCESS_DENIED 和 RESOURCE_UNAVAILABLE

| | 第一层：角色 | 第二层：具体对象 |
|---|---|---|
| 问的问题 | 这个角色能不能做这**一类**操作？ | 这个**对象**存在吗？在本人范围里吗？ |
| 看什么 | 只看可信身份的角色，不看对象 ID | AccessScope（repository 按范围过滤，取不到 = None） |
| 失败代码 | ACCESS_DENIED | RESOURCE_UNAVAILABLE |
| 例子 | FAMILY-A01 读 RES-A01、读 RES-A99：同样的 ACCESS_DENIED | STAFF-A1 读 RES-A03（存在但没分给 STAFF-A1）、读 RES-A99（不存在）：对外完全相同 |

**不存在和不可见对外完全一样**（同一个代码、同一句话、同一个 field），调用者没法用错误来试探别人的住户是否存在。
任务要同时对上机构、班次、住户和 assigned_staff_id：测试里构造了一个 `TASK-X-A01`（住户 RES-A01 对 STAFF-A1 可见，但任务分给 STAFF-A2），STAFF-A1 取不到它。

## 5. 创建 Draft 前的来源检查（纯规则）

沿用第 04 步 `docs/contracts.md` 的检查顺序（1 输入 → 2 角色 → 3 幂等 → 4 可见性 → 5 版本 → 6 确认）。本步实现第 4–6 步的纯函数 `check_draft_sources`，第 1–3 步由第 10 步的 service 先做：

1. 住户、任务、转录都必须可见，否则 RESOURCE_UNAVAILABLE；
2. 都可见但互相对不上（机构不同、任务不属于这个住户、转录不属于这个任务或住户）→ INVALID_ARGUMENT；
3. expected_transcript_version ≠ 当前版本 → VERSION_CONFLICT，details 里给出当前版本号（调用者看得到这份转录，才告诉它）；
4. 当前版本没有**针对它**的确认记录 → CONFIRMATION_REQUIRED。

**先可见性，后版本和确认**：否则看不到 TR-A03 的人，能从 VERSION_CONFLICT 或 CONFIRMATION_REQUIRED 推断别人转录的状态。

**为什么当前版本要单独确认**：确认是护士对"这一版文字"负责（护栏 G1，护士是记录的作者）。TR-A03 的 v1 被确认过，后来改成 v2（补了一条围巾）；v2 的文字护士没有确认过，所以状态是"修改后待重新确认"，不能用 v1 的确认代替。

| 转录 | 当前版本 | 确认记录 | 状态 | 检查结果 |
|---|---|---|---|---|
| TR-A01 | v1 | v1 | 当前版本已确认 | 通过（只是检查通过，没有创建 Draft） |
| TR-A02 | v1 | 无 | 当前版本未确认 | CONFIRMATION_REQUIRED |
| TR-A03 | v2 | v1 | 修改后待重新确认 | expected v2 → CONFIRMATION_REQUIRED；expected v1 → VERSION_CONFLICT（details 当前 v2） |

"当前版本"是本进程这份固定快照里的版本（第 06 步 §7）：快照不能阻止别人在磁盘上修改 JSON，**本步没有解决生产环境的实时并发问题**。

## 6. 审计规则：权限通过 ≠ 业务成功 ≠ 审计

每条审计只写：谁（principal_id、organisation_id）、做什么（use_case）、request_id、资源 ID 或来源引用、时间（Clock）、outcome 和原因代码。**不写**转录正文、政策全文、住户资料、密钥或完整请求。

| outcome | 含义 | 什么时候写 | 写到哪 |
|---|---|---|---|
| allowed | 操作**已经执行** | 读取：资料取到、返回之前；创建 Draft：和 Draft 一起提交 | 读取：AuditPort；Draft：同一个 DraftUnitOfWork（`add_success_audit`） |
| denied | 业务规则拒绝 | ACCESS_DENIED、RESOURCE_UNAVAILABLE、INVALID_ARGUMENT、VERSION_CONFLICT、CONFIRMATION_REQUIRED、IDEMPOTENCY_CONFLICT | 独立的 AuditPort |
| failed | 依赖故障 | DEPENDENCY_UNAVAILABLE | 独立的 AuditPort |

**三件事要分开**：

- **权限通过**：角色允许、对象可见。这时**不写** allowed，不能提前写一条"预告成功"的审计；
- **业务成功**：读取真的取到并返回了；Draft 真的提交了。只有这时才有 allowed；
- **审计**：如实记录最后的结果。权限通过但后面业务失败（例如 CONFIRMATION_REQUIRED、写入中断），只留一条 denied 或 failed。

**创建 Draft 中途被拒绝或失败**：先回滚草稿事务（暂存的 Draft、版本、幂等记录、成功审计全部丢弃），再经独立 AuditPort 写 denied / failed（`abandon_draft_and_reject`）。拒绝可以新增审计行，但不能新增 Draft、版本或幂等记录。

**审计写不进去**：

| 情况 | 对外 | 内部 | 数据 |
|---|---|---|---|
| 读取已经取到，但 allowed 审计写失败 | DEPENDENCY_UNAVAILABLE | `record_audit：审计写入失败`；`__cause__` = 审计的 DataAccessError | 不返回资料 |
| 原操作被拒绝，拒绝审计也写失败 | DEPENDENCY_UNAVAILABLE | `审计写入失败（…）；原操作结果 ACCESS_DENIED（…）`；`__cause__` = 审计的 DataAccessError | 不返回资料，不写业务数据 |

后一种情况对外也报 DEPENDENCY_UNAVAILABLE：审计是必需的一步，它失败了，这次调用就不算正常完成；原来的拒绝代码只留在内部，两个错误都不静默丢掉。对外错误只有固定的代码、说明和调用者自己的字段名，不带内部原因、筛选过程或别人的对象信息。

## 7. 新文件和关系

| 文件 | 做什么 | 与谁配合 |
|---|---|---|
| `src/carekind_w8/access/identity.py` | `build_trusted_identity`：principal_id + PersonnelFacts → TrustedIdentity（Principal、AccessScope、快照 ID）；对不上 → IdentityConfigError | 用 `ports.PersonnelFacts`；被 permissions、audit、演示使用 |
| `src/carekind_w8/access/permissions.py` | 权限矩阵 ROLE_PERMISSIONS；第一层 `require_role_allows` / `data_scope_for`；第二层 `require_visible`；`policy_role_of` | 用 domain 的 `policy_role_for`、`ContractError` |
| `src/carekind_w8/access/source_checks.py` | 三种转录状态；`check_draft_sources`：可见性 → 关联 → 版本 → 确认 | 用 permissions.require_visible |
| `src/carekind_w8/access/audit.py` | `AuditRecorder`、`run_audited_read`、`abandon_draft_and_reject`；审计失败的错误规则 | 用 ports 的 AuditPort、Clock、DraftUnitOfWork |
| `src/carekind_w8/ports/records.py`、`interfaces.py`（修改） | 新增 PrincipalRecord、ShiftAssignmentRecord、PersonnelFacts 和 `PersonnelSource` 接口 | identity.py 只依赖这些类型 |
| `src/carekind_w8/adapters/json_parsing.py`、`json_fixtures.py`（修改） | 固定快照多读 principals.json 和 shifts.json 的 assignments；`JsonPersonnelSource` | 第 06 步的同一份快照 |
| `src/carekind_w8/cli/access_demo.py` | 课堂演示：identity、check、policy-role、audit-fault、transcripts | 调用 access/* 和 JSON / SQLite 实现 |
| `tests/access/` | 本步 60 项测试（§8） | 内存 fake + 固定时钟；少量真实 JSON 和临时 SQLite |

`carekind_w8.access` 只导入标准库、domain 和 ports，**不导入** SQLite、JSON、MCP、W7、adapters 或 cli（`tests/access/test_access_boundaries.py` 检查）。文件读取在 adapters，规则在 access。

**快照 ID 变了**：固定快照现在多读 principals.json（第 06 步是 5 个文件，现在 6 个），`snapshot_id` 从 `66aeaecc38554e5b` 变成 `cfd3be3b4a628c66`。fixtures 本身没有改。

## 8. 测试

| 文件 | 项数 | 检查什么 |
|---|---|---|
| tests/access/test_identity.py | 18 | A1 = A01+A02、A2 = A03、B1 只有机构 B；同机构不等于分配；与第 05 步手写范围相等；family 没有范围；8 种坏数据明确失败；真实 JSON 与内存种子一致 |
| tests/access/test_permissions.py | 13 | 矩阵；family 读住户 / 任务 / 创建都 ACCESS_DENIED，RES-A01 与 RES-A99 对外相同；请求带 principal_id / role → INVALID_ARGUMENT；问题文字改不了政策角色；不可见与不存在对外相同；别人的任务即使住户可见也取不到；跨机构 |
| tests/access/test_source_checks.py | 12 | 三种状态；确认通过、未确认、v1≠v2、版本冲突 details、先可见性后版本、跨住户 / 跨任务 / 跨机构、公开错误不含转录正文 |
| tests/access/test_audit.py | 15 | allowed 字段；denied、failed；allowed 审计失败不返回资料；拒绝 + 审计失败的公开 / 内部错误和 `__cause__`；权限通过后业务失败不留成功审计；写入故障只留 failed；审计里没有住户资料或转录正文；真实 SQLite 5 项 |
| tests/access/test_access_boundaries.py | 2 | access 只导入 domain、ports；独立进程里不加载 sqlite3、mcp、W7、adapters、cli |

规则测试只用内存 repository、内存 DraftStore 和固定时钟；政策角色用 PreparedPolicySearch（按问题原文查表的替身），**不用真实向量检索代替权限测试**。

运行（在 W8 目录）：`.venv/bin/python -m unittest discover -s tests/access -t . -v`（本步 60 项）和 `.venv/bin/python -m unittest discover -s tests -v`（2026-12-14 全部 233 项，OK，skipped=3）。

## 9. 已完成 / 留给后续

| 已完成（本步） | 留给第 09 步 | 留给第 10 步 |
|---|---|---|
| 从 JSON 算出可信身份和 AccessScope；坏数据入口失败 | getResidentContext、getShiftTasks、searchPolicy 三个只读 service：输入校验、调用 `run_audited_read`、组装输出 | createProgressNoteDraft 完整 service：输入校验、幂等查找和重放、Draft 正文、调用 `check_draft_sources`、写入和审计 |
| 权限矩阵、两层判断、政策角色 | 政策检索的审计（本步只算出 policy_role，演示不执行检索） | 幂等冲突（IDEMPOTENCY_CONFLICT）的判断 |
| 来源检查纯函数（可见性 → 关联 → 版本 → 确认） | | |
| 审计规则和失败处理；内存和 SQLite 上都测过 | | |

本步**没有**：登录、生产身份系统、MCP、实时并发控制。
