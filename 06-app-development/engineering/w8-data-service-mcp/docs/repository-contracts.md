# W8 第 05 步：数据访问接口（Repository）和共享契约测试

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 13/12/2026

> 读者：老师和学员。本文件说明业务程序怎样"只依赖数据访问接口"，以及怎样用一组共用测试检查每一种实现。
> 前几步：[data-inventory.md](data-inventory.md)（盘点）、[scope-and-decisions.md](scope-and-decisions.md)（教学边界）、[fixtures-guide.md](fixtures-guide.md)（合成数据）、[contracts.md](contracts.md)（用例的输入输出和错误规则）。
> 阅读版网页：[5 repository-contracts.html](5%20repository-contracts.html)（展示用，以本文件和 Python 定义为准）。
> Python 定义：[`src/carekind_w8/ports/records.py`](../src/carekind_w8/ports/records.py)（数据类型）、[`interfaces.py`](../src/carekind_w8/ports/interfaces.py)（接口）。

**本步只定义接口，并用内存 fake 验证约定。** 没有真实 adapter（读 JSON、写 SQLite 在第 06 步），没有 W7 bridge（第 07 步），没有业务 service，没有权限策略（第 08 步），没有 MCP。fake 通过测试**只说明 fake 符合约定**，不说明任何真实存储已经可用。

## 1. 先看一个例子：读取 RES-A01

员工 `STAFF-A1` 在早班照护 `RES-A01` 之前，想看这位住户的日常上下文（第 04 步的 `getResidentContext`，例子 R1）。从业务需求到真正取数，分成五步：

| # | 谁 | 做什么 | 本步状态 |
|---|---|---|---|
| 1 | 调用者 | 发请求 `{"resident_id": "RES-A01"}`；身份 `STAFF-A1` 来自可信入口 | 第 04 步已定义输入格式 |
| 2 | service | 输入校验 → 角色检查（family 直接 `ACCESS_DENIED`）→ 根据可信 Principal 算出**数据范围** `AccessScope(ORG-A, STAFF-A1, SHIFT-A-AM → RES-A01、RES-A02)` | 后续实现；范围的计算规则在第 08 步 |
| 3 | service | 调用接口 `residents.get_resident("RES-A01", scope)`。service 只认识这个接口，不知道数据在哪里 | 接口本步已定义 |
| 4 | 接口的实现 | 找到 `RES-A01`，确认它在范围内（机构相同、在分配的住户里），返回 `ResidentRecord` | **本步只有内存 fake**；JSON / SQLite adapter 在第 06 步 |
| 5 | service | 把 `ResidentRecord` 转成第 04 步的输出 `ResidentContext`（去掉 `organisation_id`）；拿到 `None` 返回 `RESOURCE_UNAVAILABLE`；接口抛 `DataAccessError` 返回 `DEPENDENCY_UNAVAILABLE` | 后续实现 |

第 4 步换成不同的实现，第 1–3、5 步都不用改：

| 实现 | 第 4 步实际做什么 | 什么时候有 |
|---|---|---|
| 内存 fake `InMemoryResidentRepository` | 在构造时传入的字典里查 `RES-A01`，再用 `scope.includes_resident()` 判断是否在范围内 | **本步** |
| JSON adapter | 读 `fixtures/residents.json`，把这一条转成 `ResidentRecord`，同样按范围过滤 | 第 06 步 |
| SQLite adapter | 用参数化查询按 ID 和机构取一行，再按范围里的住户 ID 过滤，转成 `ResidentRecord` | 第 06 步 |

下面是**后续 service 的示意**（本步没有这段代码，只用来说明接口怎么被调用）：

```python
# 示意：后续步骤的 service，不是本步代码
def get_resident_context(principal, request, residents: ResidentRepository) -> ResidentContext:
	query = parse_get_resident_context_input(request)        # 第 04 步
	scope = access_scope_for(principal)                       # 第 08 步：只从可信身份计算
	record = residents.get_resident(query.resident_id, scope) # 本步定义的接口
	if record is None:
		raise ContractError(ErrorCode.RESOURCE_UNAVAILABLE, field="resident_id")
	return ResidentContext(record.resident_id, record.display_name, record.room, record.daily_preferences)
```

## 2. 三个概念：接口、fake、真实 adapter

| | 接口（port） | fake | 真实 adapter |
|---|---|---|---|
| 是什么 | 规定提供什么操作、接收什么、返回什么 | 用内存里的字典、列表实现接口 | 实际读文件、操作数据库或调用 W7 |
| 本步位置 | [`src/carekind_w8/ports/`](../src/carekind_w8/ports/) | [`tests/fakes/`](../tests/fakes/)（只供测试和课堂演示） | 还没有 |
| 谁使用 | 后续的 service | 契约测试、本步网页演示 | 后续的正式运行入口 |
| 能证明什么 | — | 接口的约定**说得通、能测** | 真实存储符合约定（要在第 06、07 步各自跑同一组契约测试） |

接口用标准库的 `typing.Protocol` 定义：任何类只要有同名、同参数的方法就算实现了接口，不需要继承。接口文件只导入标准库和第 04 步的 `domain`，**不导入** MCP SDK、`sqlite3`、`json`、文件读取代码或 W7（`tests/test_ports_boundaries.py` 检查）。

## 3. 数据范围和权限分工

### 3.1 AccessScope：service 算好、repository 照办

| 字段 | 中文含义 | 例子（`STAFF-A1`） |
|---|---|---|
| `organisation_id` | 所属机构 | `ORG-A` |
| `principal_id` | 当前操作人；任务按"分配给谁"过滤 | `STAFF-A1` |
| `assignments` | 在哪个班次负责哪些住户（复用第 04 步的 `ShiftAssignmentScope`） | `SHIFT-A-AM` → `RES-A01`、`RES-A02` |

- `AccessScope` 由**可信上层**（后续的 service）根据可信 Principal 计算，不来自请求参数。接口不接收调用者自己提交的 `role` 或 `organisation_id`。
- 本步测试里**直接构造** `AccessScope`，代表"service 已经算好的范围"。谁能得到什么范围（例如家属的 `related_resident_ids` 有没有用）由第 08 步决定。
- 第 04 步的 `Scope` 描述"这个人是谁、被分配了什么"；`AccessScope` 描述"这一次允许读哪些数据"。repository 只看后者，所以不需要知道 staff / family 的规则。

"在范围内"只在 [`records.py`](../src/carekind_w8/ports/records.py) 的 `AccessScope` 里定义一次，每条都**先比对机构**：

| 对象 | 在范围内的条件 |
|---|---|
| 住户 | 机构相同，且在 `assignments` 的某个住户列表里 |
| 班次 | 机构相同，且是 `assignments` 里的班次 |
| 任务 | 机构相同，`assigned_staff_id` 是当前操作人，且（班次, 住户）在 `assignments` 里 |
| 转录 | 机构相同，所属任务在范围内，且住户与任务一致（由 repository 实现判断） |

### 3.2 谁负责什么

| | service（后续步骤） | repository（本步定义接口） |
|---|---|---|
| 当前主体能不能做这个动作（例如 family 不能读住户） | ✓ | ✗ |
| 计算可访问范围 | ✓（第 08 步） | ✗ |
| 按给定范围读写，不返回范围外的数据 | — | ✓ |
| 转录当前版本是否已确认、版本是否可用 | ✓ | ✗（只原样返回全部版本和确认记录） |
| Draft 正文怎么组装 | ✓ | ✗（只保存） |
| 把 `None` / `DataAccessError` 转成第 04 步的错误代码 | ✓ | ✗ |

### 3.3 四条统一语义

| 情况 | 接口的结果 | 后续 service 的对外错误 |
|---|---|---|
| 单个对象不存在，或不在范围内 | `None`（两者完全一样） | `RESOURCE_UNAVAILABLE` |
| 列表没有可见记录 | 空 `tuple`，不是错误 | 正常结果（例如第 04 步 T5） |
| 文件、数据库或检索故障 | 抛 `DataAccessError`，**不能**返回 `None` 或空 `tuple` | `DEPENDENCY_UNAVAILABLE` |
| 别的机构、未分配的对象 | 即使传入了它的 ID，甚至范围里误写了它的 ID，也取不回来 | `RESOURCE_UNAVAILABLE` |

本步验证的是"**给定范围时取数正确**"。没有实现登录认证，也没有实现第 08 步的权限策略。

## 4. 新增的数据类型

repository 需要一些第 04 步没有的结构。它们都在 [`records.py`](../src/carekind_w8/ports/records.py)，与存储方式无关：

| 类型 | 表示什么 | 和第 04 步用例类型的区别 |
|---|---|---|
| `ResidentRecord` | 存储里的一位住户 | 比用例输出 `ResidentContext` 多 `organisation_id`；service 对外只返回后者 |
| `ShiftRecord`、`TaskRecord` | 班次、任务 | 比 `ShiftTasks` / `ShiftTask` 多机构和 `assigned_staff_id`；班次的员工分配不在这里，经 `AccessScope` 传入 |
| `TranscriptRecord`（含 `TranscriptVersion`、`TranscriptConfirmation`） | 转录的全部版本和全部确认 | 第 04 步没有读取转录的用例；只在 service 内部用来判断确认和版本 |
| `DraftRecord`、`DraftVersionRecord` | 存储里的 Draft 和它的某一版正文 | 第 04 步的 `ProgressNoteDraftCreated` 是创建结果，不含正文 |
| `IdempotencyScope`、`IdempotencyRecord` | 幂等记录的作用域和内容 | 内容里保存第 04 步的 `ProgressNoteDraftCreated`，重试时原样返回 |
| `AuditEvent` | 一次操作的审计事件 | 第 04 步没有审计类型 |
| `AccessScope` | 本次允许读的数据范围 | 见 §3.1 |
| `DataAccessError`、`IdempotencyKeyTaken` | 接口的两种异常 | service 再转成第 04 步的 `ContractError` |

直接复用的第 04 步类型：`ShiftAssignmentScope`、`TranscriptSourceRef`、`ProgressNoteDraftCreated`、`PolicySearchResult`（含 `PolicyHit`、`PolicySourceRef`、`PolicyIndexRef`）、`SearchPolicyInput`、`ErrorCode`。

- 记录都是 frozen dataclass，集合字段**只接受 tuple**：调用者拿到返回值后改不了它，也就改不了存储。
- 字段名与第 03 步 fixtures 相同（`tests/contracts/test_seed_matches_fixtures.py` 逐字段核对）。
- service 拿到的永远是这些记录，**拿不到**原始 JSON 字典或数据库连接。
- 第 04 步的 `models.py`、`errors.py` 本步**没有修改**。

## 5. 每个接口

只定义四个目标功能实际需要的操作。没有通用 CRUD、`execute_sql` 或万能查询接口。

### 5.1 ResidentRepository

| 项目 | 约定 |
|---|---|
| 哪个用例需要 | `getResidentContext`；创建 Draft 前重新读取住户 |
| 操作 | `get_resident(resident_id: str, scope: AccessScope) -> ResidentRecord \| None` |
| 找不到 / 范围外 | `None` |
| 空列表 | 不适用（单对象） |
| 重复写入 | 不适用（只读） |
| 依赖故障 | `DataAccessError` |
| 数据范围 | `scope.includes_resident()` |
| 不变量 | 返回的记录与存储一致、不可修改；机构不同一定返回 `None` |
| 属于 service 的检查 | 角色（family → `ACCESS_DENIED`）、范围计算、转成 `ResidentContext` |

### 5.2 TaskRepository

| 项目 | 约定 |
|---|---|
| 哪个用例需要 | `getShiftTasks`；创建 Draft 前重新读取任务 |
| 操作 | `get_shift(shift_id, scope) -> ShiftRecord \| None`；`list_tasks_for_shift(shift_id, scope) -> tuple[TaskRecord, ...]`；`get_task(task_id, scope) -> TaskRecord \| None` |
| 找不到 / 范围外 | `get_shift`、`get_task` 返回 `None` |
| 空列表 | `list_tasks_for_shift` 返回 `()`：班次看不到、班次里没有任务、任务都不属于当前操作人，三种都是 `()` |
| 重复写入 | 不适用（只读） |
| 依赖故障 | 三个操作都抛 `DataAccessError` |
| 数据范围 | `includes_shift()`、`includes_task()` |
| 不变量 | 列表按 `task_id` 排序；同一班次里只返回分配给 `scope.principal_id` 的任务（即使住户同时分配给别人） |
| 属于 service 的检查 | 用 `get_shift` 是否为 `None` 区分"看不到这个班次"（`RESOURCE_UNAVAILABLE`）和"班次里没有任务"（正常的空列表）；转成 `ShiftTasks`（不返回 `assigned_staff_id`） |

### 5.3 TranscriptRepository

| 项目 | 约定 |
|---|---|
| 哪个用例需要 | 创建 Draft 前重新读取转录的版本和确认 |
| 操作 | `get_transcript(transcript_id, scope) -> TranscriptRecord \| None` |
| 找不到 / 范围外 | `None`（所属任务不在范围内也是 `None`） |
| 重复写入 | 不适用（只读） |
| 依赖故障 | `DataAccessError` |
| 不变量 | 全部版本、全部确认原样返回：不合并、不丢弃旧版本的确认，也不把旧确认算到新版本上（`TR-A03` 返回 v1、v2 和只属于 v1 的确认） |
| 属于 service 的检查 | 当前版本是否有确认（`CONFIRMATION_REQUIRED`）、`expected_transcript_version` 是否等于当前版本（`VERSION_CONFLICT`）、住户/任务/转录是否互相对应 |

### 5.4 PolicySearchPort

| 项目 | 约定 |
|---|---|
| 哪个用例需要 | `searchPolicy` |
| 操作 | `search(query: SearchPolicyInput, policy_role: str) -> PolicySearchResult`（第 04 步的输出类型） |
| 没有匹配 | 正常结果：`hits` 为空，`no_match_reason` 有说明，`unverified` 为空 |
| 依赖故障 | 索引或模型不可用抛 `DataAccessError`，不能返回空结果 |
| 数据范围 | `policy_role` 由 service 从可信身份映射（第 04 步 §2.3），不来自请求 |
| 不变量 | 回显 `policy_role`、`as_of`、`top_k`；`hits` 不超过 `top_k`，`rank` 从 1 连续递增；每个片段保留完整来源（文档、版本、章节、块、路径、字符位置）；生效日期未验证的片段写进 `unverified`；`relevance_note` 固定 |
| 属于 service 的检查 | 角色映射；把 `DataAccessError` 转成 `DEPENDENCY_UNAVAILABLE` |

`unverified` 和 `no_match_reason` 的写法在 `records.py` 里定义一次，fake 和第 07 步的 W7 bridge 共用。

### 5.5 DraftStore / DraftUnitOfWork

| 项目 | 约定 |
|---|---|
| 哪个用例需要 | `createProgressNoteDraft` |
| 操作 | `DraftStore.begin() -> DraftUnitOfWork`；unit of work 上有 `find_idempotency_record`、`next_draft_id`、`add_draft`、`add_draft_version`、`add_idempotency_record`、`add_success_audit`、`commit`、`rollback` |
| 找不到 | `find_idempotency_record` 在同一作用域里没有记录时返回 `None` |
| 重复写入 | 同一幂等作用域已有记录时，`commit` 抛 `IdempotencyKeyTaken`，本次全部不生效 |
| 依赖故障 | 任何一步抛 `DataAccessError`，本次全部不生效 |
| 不变量 | 见 §6 |
| 属于 service 的检查 | 角色、可见性、版本、确认、正文组装、比较请求指纹（同 / 不同请求） |

### 5.6 AuditPort

| 项目 | 约定 |
|---|---|
| 哪个用例需要 | 四个用例都可以用：记录读取的允许、业务拒绝和失败 |
| 操作 | `record(event: AuditEvent) -> None` |
| 依赖故障 | 抛 `DataAccessError`，不能静默忽略 |
| 不变量 | `outcome` 只能是 `allowed` / `denied` / `failed`；`allowed` 不带错误代码，另外两种必须带；只记 ID、用例和结果，不记转录正文、住户资料、SQL 或 stacktrace |
| 和 Draft 事务的关系 | 独立：业务被拒绝或事务失败后，仍可以单独写一条拒绝/失败审计 |

### 5.7 Clock

| 项目 | 约定 |
|---|---|
| 哪个用例需要 | 创建 Draft 时的 `created_at`、审计时间 |
| 操作 | `now() -> datetime`，必须带时区 |
| 测试 | `FixedClock` 固定返回 fixtures 的 `example_now`（`2026-12-11T16:00:00+11:00`），每次结果一样 |

## 6. Draft、幂等和审计的写入约定

### 6.1 一次成功创建 = 一个 unit of work

```
with drafts.begin() as unit:
	已有记录 = unit.find_idempotency_record(作用域)      # 同 key 同请求 → service 返回旧结果；不同请求 → IDEMPOTENCY_CONFLICT
	draft_id = unit.next_draft_id()
	unit.add_draft(DraftRecord(...status="draft", review_required=True...))
	unit.add_draft_version(DraftVersionRecord(draft_id, 1, 正文, ...))
	unit.add_idempotency_record(IdempotencyRecord(作用域, 请求指纹, 创建结果))
	unit.add_success_audit(AuditEvent(..., outcome="allowed"))
	unit.commit()
```

- **四样东西一起提交**：Draft、初始版本、幂等记录、成功审计。任何一步失败（包括成功审计写不进去），全部不生效，不留下半条 Draft、版本或成功记录。
- 没有调用 `commit` 就离开 `with`，或中途抛出异常：暂存的写入全部丢弃，异常照常向外抛出。
- 每份 Draft 必须带它的当前版本，否则 `commit` 拒绝（`ValueError`），什么都不写。
- `DraftRecord` 构造时只接受 `status="draft"`、`review_required=True`（护栏 G1）。
- `next_draft_id` 分配的 ID 回滚后也不再使用（和数据库序列一样会"跳号"）。
- unit of work 只收 `allowed` 的成功审计；拒绝和失败走 `AuditPort`。

### 6.2 幂等记录

- **作用域** = 机构 + 可信主体 + 用例 + `idempotency_key`。`STAFF-A1` 和 `STAFF-A2` 用同一个 key 互不影响；同一个 key 在别的用例里也查不到。
- 记录内容：请求指纹（第 04 步 `request_fingerprint()`，除 key 外四个字段的 SHA-256）和第一次的创建结果（`is_replay=false`）。
- 与第 04 步错误规则一致：
	- 同 key、指纹相同 → service 返回保存的结果，标 `is_replay=true`，不新建 Draft（D2）；
	- 同 key、指纹不同 → `IDEMPOTENCY_CONFLICT`（D3）。
	- 比较指纹是 service 的事；接口负责"按作用域找到记录"和"同一作用域只能提交一次"。
- 提交时再检查一次：如果另一个请求在本次 `begin` 之后先提交了同一个作用域，`commit` 抛 `IdempotencyKeyTaken`，本次全部不生效；service 之后重新读取记录，再按上面两条处理。

### 6.3 拒绝和失败的审计

- 业务拒绝（例如 `CONFIRMATION_REQUIRED`）**不能留下 Draft**，但可以通过 `AuditPort.record` 留下一条独立的 `denied` 审计。
- 事务失败回滚后，可以再写一条独立的 `failed` 审计。
- 审计写入失败抛 `DataAccessError`，**不能静默忽略**。service 怎样对外报告由后续步骤决定，但不能当作成功。

### 6.4 fake 能证明什么，不能证明什么

- **能**：可观察行为。提交后四样都在；任何一步失败后，读回的数据和开始前完全一样；同一作用域第二次提交被拒绝。
- **不能**：SQLite 事务是否真的原子、两个进程同时提交时是否只有一个成功、断电后数据是否完整。这些要在第 06 步对 SQLite adapter 运行同一组契约测试，并另外做并发检查。

## 7. 内存 fake

都在 [`tests/fakes/`](../tests/fakes/)，只供测试和课堂演示，不接入任何正式运行入口。

| 类 | 实现的接口 | 说明 |
|---|---|---|
| `InMemoryResidentRepository` | `ResidentRepository` | 字典按 ID 存住户 |
| `InMemoryTaskRepository` | `TaskRepository` | 字典存班次和任务 |
| `InMemoryTranscriptRepository` | `TranscriptRepository` | 构造时也要传入任务，用来判断转录是否在范围内 |
| `PreparedPolicySearch` | `PolicySearchPort` | 按 `(policy_role, question)` 原样查表，再按 `top_k` 截断。**不是 embedding 或语义检索**：问题换一个字就查不到，`as_of` 只回显不筛选 |
| `InMemoryDraftStore` | `DraftStore` 和 `AuditPort` | 暂存写入，`commit` 时在状态副本上写完再替换；可以注入写入故障 |
| `FixedClock` | `Clock` | 固定时间 |

- 数据**只通过构造参数**传入。fake 不读 fixtures 文件、不写文件、不连 SQLite、不调用 W7 或模型。
- 构造时把传入的序列复制成自己的字典：调用者事后清空自己的列表，不影响 fake。
- 返回 frozen 记录和 tuple：调用者无法修改返回值，也就无法修改存储。
- 可预测的 ID：`DRAFT-MEM-0001`、`DRAFT-MEM-0002`……
- 故障注入：读取类用 `unavailable=True`；写入类用 `fail_at`，可选 `find_idempotency_record`、`add_draft`、`add_draft_version`、`add_idempotency_record`、`add_success_audit`、`commit_midway`（提交写到一半中断）、`record_audit`。

## 8. 共享契约测试

### 8.1 结构

| 文件 | 内容 |
|---|---|
| [`tests/contracts/read_contracts.py`](../tests/contracts/read_contracts.py) | 读取接口的共用断言：`ResidentRepositoryContract`、`TaskRepositoryContract`、`TranscriptRepositoryContract`、`PolicySearchContract`，以及任何政策检索实现都要满足的 `assert_policy_result_invariants` |
| [`tests/contracts/write_contracts.py`](../tests/contracts/write_contracts.py) | 写入的共用断言：`DraftUnitOfWorkContract`、`AuditPortContract` |
| [`tests/contracts/seed.py`](../tests/contracts/seed.py) | 种子数据：从 fixtures 手工抄写的记录、三名员工的 `AccessScope`、W7 已保存运行记录里的 3 个政策片段 |
| [`tests/contracts/test_memory_fakes.py`](../tests/contracts/test_memory_fakes.py) | 把内存 fake 接到共用断言上运行，另有 4 项只针对 fake 的检查 |
| [`tests/contracts/test_seed_matches_fixtures.py`](../tests/contracts/test_seed_matches_fixtures.py) | 种子与 fixtures、W7 运行记录逐字段一致 |
| [`tests/test_ports_boundaries.py`](../tests/test_ports_boundaries.py) | 接口和 fake 不依赖 MCP、SQLite、文件读写或 W7 |

共用断言写成 mixin（不继承 `TestCase`，自己不会被收集）。具体实现的测试类同时继承 mixin 和 `unittest.TestCase`，只需实现工厂方法：把与存储无关的种子记录放进自己的存储，返回接口实现。第 06 步的 adapter 大致这样复用（**示意，本步没有这段代码**）：

```python
class SqliteResidentRepositoryTest(ResidentRepositoryContract, unittest.TestCase):
	def build_resident_repository(self, residents, *, unavailable=False):
		# 把 residents 写进临时数据库；unavailable=True 时返回一个连接已关闭的实现
		...
```

### 8.2 哪些测试适用于哪种实现

| 共用测试 | 内存 fake（本步） | JSON / SQLite adapter（第 06 步） | W7 bridge（第 07 步） |
|---|---|---|---|
| Resident / Task / Transcript 契约 | 已通过 | 应当适用，**未运行** | 不适用 |
| `PolicySearchContract` 前三项（需要预置片段） | 已通过 | 不适用 | 不适用（W7 不能预置数据） |
| `assert_policy_result_invariants`、检索故障项 | 已通过 | 不适用 | 应当适用，**未运行** |
| `DraftUnitOfWorkContract`、`AuditPortContract` | 已通过 | SQLite 应当适用，**未运行**；故障注入方式要另行设计 | 不适用 |

### 8.3 覆盖了什么

| 要求 | 测试（都按最终数据断言，不数方法调用次数） |
|---|---|
| 范围内按 ID 读取成功 | `test_reads_resident_in_scope`、`test_reads_shift_in_scope_and_hides_others`、`test_get_task_uses_assignment_not_organisation` |
| 不存在或范围外返回 `None` | `test_out_of_scope_and_unknown_look_the_same`、`test_transcript_of_unassigned_task_is_missing` |
| 多机构 / 未分配：传入 ID 也取不回 | `test_other_organisation_is_not_returned_even_if_scope_lists_its_id`、`test_task_of_another_staff_is_hidden_even_if_resident_is_shared` |
| 没有任务时返回空集合 | `test_no_visible_tasks_is_an_empty_tuple` |
| 输出类型和必要字段 | 各读取测试比对完整记录；`assert_policy_result_invariants` |
| 返回值不能修改存储 | 两项 `test_caller_changes_do_not_reach_storage` |
| 故障不伪装成"没有结果" | 四项 `*_failure_*` 读取测试、`test_lookup_failure_is_not_reported_as_no_record` |
| 转录版本和确认准确 | `test_keeps_every_version_and_confirmation`、`test_unconfirmed_transcript_has_no_confirmation` |
| 政策来源和未验证状态不丢 | `test_sources_and_unverified_dates_are_kept`、`test_top_k_limits_hits`、`test_no_match_is_a_normal_empty_result` |
| 幂等区分相同 / 不同请求，作用域隔离 | `test_record_tells_same_request_from_different_request`、`test_idempotency_lookup_is_scoped`、`test_same_key_for_different_principals_does_not_collide`、`test_second_commit_with_taken_key_changes_nothing` |
| 成功写入整体提交 | `test_success_commits_all_four_together` |
| 中途失败没有半条记录 | `test_failure_midway_leaves_no_partial_writes`（4 个故障点）、`test_leaving_without_commit_stores_nothing`、`test_draft_without_initial_version_cannot_commit` |
| 成功审计失败时整体回滚 | `test_success_audit_failure_rolls_back_everything` |
| 独立审计可写、失败能报告 | `test_denial_is_audited_without_any_draft`、`test_failed_transaction_can_still_leave_a_failure_audit`、`test_audit_write_failure_is_reported` |

### 8.4 测试本身有效吗：变异检查

故意把代码改坏，确认至少有一项测试失败；每次检查后恢复原文件并核对哈希。8 种改法全部被发现：

| 故意的错误 | 失败的测试 |
|---|---|
| 范围不比对机构 | `test_other_organisation_is_not_returned_even_if_scope_lists_its_id` |
| 任务不看分配给谁 | `test_task_of_another_staff_is_hidden_even_if_resident_is_shared` |
| 故障时返回 `None`（假装没有记录） | 3 类共 6 项故障测试 |
| `commit` 直接改正式状态（不原子） | `test_failure_midway_leaves_no_partial_writes`、`test_second_commit_with_taken_key_changes_nothing` |
| 幂等 key 不分主体，全局共用 | `test_idempotency_lookup_is_scoped` |
| 任务列表返回可变 list | 3 项 |
| 独立审计写入失败被吞掉 | `test_audit_write_failure_is_reported` |
| 转录只返回当前版本 | `test_keeps_every_version_and_confirmation` |

第一次检查时"任务不看分配给谁"没有被发现，因为现有样本里未分配的住户已经把任务挡住了。随后补了 `test_task_of_another_staff_is_hidden_even_if_resident_is_shared`（构造的范围：A1 也负责 `RES-A03`，但 `TASK-A03` 仍分配给 `STAFF-A2`），再次检查才全部被发现。

## 9. 运行和结果

运行方法见 [W8 README](../README.md) 的"运行第 05 步的接口契约测试"。

**13/12/2026 21:02 AEDT 实际运行结果**（W8 目录，`.venv` Python 3.12）：

| 测试文件 | 数量 | 结果 |
|---|---|---|
| `tests/contracts/test_memory_fakes.py`（共用契约 36 项 + fake 自身 4 项） | 40 | 全部通过 |
| `tests/contracts/test_seed_matches_fixtures.py` | 3 | 全部通过 |
| `tests/test_ports_boundaries.py` | 3 | 全部通过 |
| 第 04 步 `tests/test_domain_contracts.py` | 26 | 全部通过 |
| 第 03 步 `tests/test_validate_fixtures.py` | 15 | 全部通过 |
| **合计** | **87** | **OK** |

- 共用契约 36 项的分布：住户 6、任务 7、转录 4、政策 4、Draft unit of work 12、审计 3。
- **确认新目录确实被收集**：`-v` 输出里出现了 `contracts.test_memory_fakes.InMemoryResidentRepositoryTest` 等 7 个测试类、`contracts.test_seed_matches_fixtures` 的 3 项，总数从第 04 步的 41 增加到 87。没有只看最后的 `OK`。
- 第 03 步数据校验：8 项检查，0 个错误，退出码 0（fixtures 没有改动）。
- 只通过的是**内存 fake**。没有任何真实 adapter 运行过这些测试。

## 10. 未验证 / 不在本步

- 读 JSON、写 SQLite 的 adapter（第 06 步），W7 bridge 和真实检索（第 07 步），业务 service，权限策略和 `AccessScope` 的计算规则（第 08 步），MCP。
- SQLite 事务原子性、并发提交、崩溃恢复：fake 不能证明。
- 审计保留期：仍待确认（[scope-and-decisions.md §8](scope-and-decisions.md)），本步不实现清理。
- 网页只在 Chromium 里检查过。

## 11. 发现的问题（没有修改前几步的定义或样本）

1. **检查和写入之间的时间差**：第 04 步规定先读住户、任务、转录，再检查版本和确认，最后创建。读取走 repository，写入走 unit of work，两者不在同一个事务里；如果转录恰好在检查之后、提交之前被改成新版本，Draft 会依据一个已经不是当前版本的转录。内存 fake 体现不出这个问题。第 06 步实现 SQLite 时需要决定：在同一个事务里重新读取转录版本，还是在提交时再核对一次。
2. **W7 运行记录里这 3 个片段对 staff 也可见**（`allowed_roles` 含 `family`、`staff`）。fake 故意只为 `family` 准备片段，用来检查"按传入的 `policy_role` 取数"，**不代表**真实检索里 staff 查不到。真实的角色筛选要在第 07 步验证。
3. **fixtures 没有 Draft、幂等和审计数据**：写入侧的契约测试都从空存储开始。
4. **拒绝审计写入失败时对外怎么报告**还没有约定：接口只保证失败会被报告，不会被吞掉。

## 12. 下一步

第 06 步实现 JSON / SQLite adapter，并让它们运行本步的共用契约测试。本步没有提前实现。

> 14/12/2026 补充：第 06 步已完成，见 [`storage-adapters.md`](storage-adapters.md)。§11 第 1 条（版本时间差）在第 06 步采用"固定快照"作为教学边界，没有解决生产并发（storage-adapters.md §7）。以上第 05 步的内容和结果保持原样。
