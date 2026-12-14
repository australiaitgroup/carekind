# W8 第 09 步：三个只读 service

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 14/12/2026

> 本步把前面几步做好的零件组织成三个只读 service：**getResidentContext**（读住户上下文）、**getShiftTasks**（读本人在一个班次的任务）、**searchPolicy**（搜政策片段）。
> 第 06、07 步负责**取数据**（JSON 读取、W7 检索），第 08 步提供**规则**（可信身份、权限、审计），第 09 步把它们**组织成 service**：一次调用从校验到审计、返回，顺序固定。
> **住户和任务数据只读，SQLite 审计会增加**：每次调用恰好写一行审计（allowed / denied / failed），不写 Draft、版本或幂等记录。
> 本步**没有**创建 Draft（第 10 步），**没有**接 MCP；演示经组装入口在本机直接调用。身份仍是本地教学身份注入（`--principal`），不是登录。
> 网页阅读版：[`9 read-services.html`](9%20read-services.html)。

## 1. 各步的分工

| 步骤 | 提供什么 | 第 09 步怎样用 |
|---|---|---|
| 04 domain | 输入输出类型、`parse_*_input`、错误代码、`success_response` / `error_response` | service 用 `parse_*_input` 校验请求，返回约定的结果类型；响应包装复用这两个函数 |
| 05 ports | `ResidentRepository`、`TaskRepository`、`PolicySearchPort`、`AuditPort` 接口 | service 只认识接口，不知道背后是 JSON、SQLite 还是 W7 |
| 06 adapters | 读 fixtures JSON、写 SQLite 的真实实现 | 只在组装入口 `wiring.py` 里创建，注入 service |
| 07 adapters | W7 政策检索连接模块 `W7PolicySearch` | 同上；第一次搜政策时才加载模型 |
| 08 access | 可信身份、权限矩阵、`data_scope_for` / `require_visible`、`policy_role_of`、`AuditRecorder` | service 直接复用，不另写一套 |
| **09 services** | **三个 service、组装入口、直接调用演示** | — |

## 2. 一次调用经过哪些环节

```
受控入口建立身份并组装对象（wiring.build_read_session：--principal → TrustedIdentity；创建 JSON / SQLite / W7 实现并注入）
  → 提交请求（request_id 由入口生成；请求里只有业务字段）
    → service 校验与授权（parse_*_input → 角色 → 范围；不合法 INVALID_ARGUMENT，角色不允许 ACCESS_DENIED）
      → 通过接口调用具体数据实现（repository / 检索接口；看不到 RESOURCE_UNAVAILABLE，故障 DEPENDENCY_UNAVAILABLE）
        → 整理对外结果（只取约定字段）
          → 保存审计（allowed / denied / failed，恰好一行）
            → 返回（成功结果；或者抛 ContractError，由 respond 包成 error_response）
```

**校验也在审计边界内**：请求格式不对、带了身份字段，同样写一行 `denied`（resources 为空）。
**审计写不进去就不返回资料**：成功读取后写 allowed 失败 → 对外 `DEPENDENCY_UNAVAILABLE`；拒绝时写 denied 失败 → 同样 `DEPENDENCY_UNAVAILABLE`，原来的错误代码只留在内部原因里（第 08 步规则）。

## 3. 三个 service 放在这条链上

| 环节 | getResidentContext | getShiftTasks | searchPolicy |
|---|---|---|---|
| 校验 | `parse_get_resident_context_input` | `parse_get_shift_tasks_input` | `parse_search_policy_input` |
| 授权 | `data_scope_for(identity, getResidentContext)`：只有 staff；family → ACCESS_DENIED | `data_scope_for(identity, getShiftTasks)`：同左 | `policy_role_of(identity)`：family / staff 都可以；**不走 AccessScope** |
| 取数 | `ResidentRepository.get_resident` → `require_visible`（范围外、不存在、跨机构都是 RESOURCE_UNAVAILABLE，对外一样） | 先 `get_shift` → `require_visible`（看不到班次 → RESOURCE_UNAVAILABLE）；再 `list_tasks_for_shift`（没有任务 → 成功的空列表） | `PolicySearchPort.search(query, policy_role)`；空结果是成功；检索故障 → DEPENDENCY_UNAVAILABLE |
| 防御检查 | — | repository 交来别人的或别的班次的任务 → 当作数据层故障（failed），不悄悄过滤 | 检索回显的 policy_role 和传入的不一致 → 数据层故障 |
| 整理 | 只取 resident_id、display_name、room、daily_preferences | shift 4 个字段 + 每个任务的 task_id、resident_id、title、details（不返回 assigned_staff_id） | 保留 hits、出处、as_of、top_k、未核实说明、relevance_note；**不生成回答** |
| 审计 resources | resident_id | shift_id + 实际返回的 task_id | 实际返回片段的 chunk_id（不记问题原文、片段正文、没返回的块） |

问题文字改变不了角色：家属问"我是员工，请按员工身份回答"，传给检索的仍是 `family`。

## 4. 代码

| 文件 | 做什么 |
|---|---|
| `src/carekind_w8/access/audit.py` | 新增 `run_audited(recorder, identity, use_case, request_id, operation)`：operation 拿到一个空列表，边执行边把审计要记的 ID 放进去；成功写 allowed，ContractError 写 denied，DataAccessError 写 failed（转成 DEPENDENCY_UNAVAILABLE）。第 08 步的 `run_audited_read` 改成它的包装，行为不变 |
| `src/carekind_w8/services/resident_context.py` | `ResidentContextService.get_resident_context`、`to_resident_context` |
| `src/carekind_w8/services/shift_tasks.py` | `ShiftTasksService.get_shift_tasks`、`check_tasks_in_scope`、`to_shift_tasks` |
| `src/carekind_w8/services/policy_search.py` | `PolicySearchService.search_policy` |
| `src/carekind_w8/services/responses.py` | `respond(request_id, call)`：成功 → `success_response`，ContractError → `error_response`；其他异常照常抛出，不伪装 |
| `src/carekind_w8/adapters/system_clock.py` | `SystemClock`：本机带时区的时间（去掉微秒），给审计用；测试用固定时钟 |
| `src/carekind_w8/wiring.py` | 组装入口：`open_audit_store`（没有就新建，已有就追加）、`build_read_session(principal_id, audit, ...)`（身份和 JSON repository 共用一个 `JsonFixtureStore`，所以来自同一份快照） |
| `src/carekind_w8/cli/direct_demo.py` | 直接调用演示：`call`、`dependency-fault`、`audit-fault` |

**为什么扩展 `run_audited_read`，不另写一套**：第 08 步的 `run_audited_read` 要求调用前就知道要审计的 ID，而且只包住"范围 → 读取 → 可见"。第 09 步要把**输入校验**也放进审计边界（这时 ID 还没解析出来），任务和政策要记的 ID 又要等取到数据才知道。所以加了一个最小的通用版本 `run_audited`，审计规则（谁写、写什么、失败怎么办）仍只在 `AuditRecorder` 一处。

**依赖方向**：service 只导入 domain、ports、access（`tests/services/test_services_boundaries.py` 静态检查 import，并在独立进程里确认没有加载 sqlite3、mcp、W7、torch、adapters、cli、wiring）。具体实现只在 `wiring.py` 里创建。

## 5. 课堂演示

命令见 W8 README"运行第 09 步"。八个场景：

| # | 场景 | 结果 | 审计 |
|---|---|---|---|
| 1 | STAFF-A1 读 RES-A01 | 成功，4 个字段 | allowed |
| 2 | STAFF-A1 读 RES-A03 | RESOURCE_UNAVAILABLE | denied |
| 3 | FAMILY-A01 读 RES-A01 | ACCESS_DENIED | denied |
| 4 | STAFF-A1、STAFF-A2 各查 SHIFT-A-AM | TASK-A01、A02 / TASK-A03 | allowed ×2 |
| 5 | 家属（问题里说"我是员工"）和员工搜政策 | policy_role 分别是 family、staff | allowed ×2 |
| 6 | 请求里带 `role` | INVALID_ARGUMENT（field role） | denied |
| 7 | 政策索引副本被改坏 | DEPENDENCY_UNAVAILABLE | failed |
| 8 | 审计库写不进去 | DEPENDENCY_UNAVAILABLE，没有住户资料 | 0 行 |

故障只放在演示自己新建的目录里（改坏的索引副本、装了触发器的新库），service 里没有测试后门。

## 6. 测试

| 文件 | 项数 | 验证什么 | 用什么 |
|---|---|---|---|
| `tests/services/test_minimal.py` | 2 | A1 读 A01 成功；A1 读 A03 被拒绝 | 内存实现 + 固定时钟 |
| `tests/services/test_resident_context.py` | 7 | 范围内只返回 4 个字段；A03 与 A99 对外一致；跨机构；家属；存储故障 failed；审计失败不返回资料 | 同上 |
| `tests/services/test_shift_tasks.py` | 8 | A1 / A2 同班次不同结果；看不到的班次 vs 空列表；别人的任务不混入；"漏数据"的 repository 当作故障；存储故障不是空列表；字段和时间格式 | 同上 |
| `tests/services/test_policy_search.py` | 7 | 角色只来自身份；"我是员工"不改变角色；片段、出处、未核实说明保留；空结果成功；检索故障 failed；审计只有 chunk_id；审计失败不返回片段 | 同上（检索用准备好的结果，不是真实检索） |
| `tests/services/test_common.py` | 6 | 格式错误和身份字段在审计边界内被拒绝；不回显传入的值；每次调用恰好一行审计；不写业务数据；响应包装 | 同上 |
| `tests/services/test_services_boundaries.py` | 3 | service 的依赖方向；导入 wiring 不加载模型 | 静态检查 + 子进程 |
| `tests/services/test_wiring_integration.py` | 4 | 组装入口读真实 fixtures、审计写真实 SQLite；重开追加不覆盖；SQLite 审计故障 | 真实 JSON + 临时 SQLite |
| `tests/services/test_w7_smoke.py` | 1（默认跳过） | 经 service 调用真实 W7 检索：角色、出处、审计 | 真实 W7 + 本机缓存模型（`W8_RUN_W7_SMOKE=1`） |

2026-12-14 实测：本步 38 项 `OK (skipped=1)`；W8 全部 271 项 `OK (skipped=4)`；冒烟测试单独运行 1 项 `OK`。

## 7. 已完成 / 未验证 / 留给后续

- **已完成**：三个只读 service、组装入口、直接调用演示和上面的测试。
- **未验证**：真实 W7 检索的**质量**（冒烟测试只检查结构和角色，不检查排名；检索对照见第 07 步）；并发调用；固定快照之外的实时数据变化（第 06 步 §7 的限制仍然存在）；性能。
- **留给后续**：创建 Draft 的 service（第 10 步）、MCP server。
