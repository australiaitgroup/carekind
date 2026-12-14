# W8 第 10 步：createProgressNoteDraft 业务服务

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 14/12/2026

> 本步实现第一个**会写数据**的 service：**createProgressNoteDraft**。它根据一份**已确认的转录版本**，创建一份**待人工审核的本地教学草稿**。
> 第 06 步证明的是"存储能正确保存"：给它四类记录，它要么全写进去，要么一条都不留。第 10 步的 service 负责两件存储不管的事：先判断**这次能不能创建**，再把**完整的一次保存**组织好。
> **只创建待审核草稿**：不确认、不发布、不完成任务、不改转录，也不写入任何真实护理系统。正文用固定模板生成，**不调用任何模型**。没有接 MCP，演示经组装入口在本机直接调用。身份仍是本地教学身份注入（`--principal`），不是登录。
> 网页阅读版：[`10 create-draft-service.html`](10%20create-draft-service.html)。

## 1. 第 06 步和第 10 步的分工

| | 第 06 步 存储（`SqliteDraftStore`） | 第 10 步 service（`CreateDraftService`） |
|---|---|---|
| 回答的问题 | 给我的四类记录能不能一起保存？ | 这个人现在能不能依据这份转录创建草稿？能的话保存什么？ |
| 知道谁在调用吗 | 不知道 | 知道：TrustedIdentity 由受控入口给出 |
| 检查角色、范围、确认状态、版本 | 不检查 | 检查（复用第 08 步的 `data_scope_for`、`check_draft_sources`） |
| 防重复提交 | 只靠主键保证同一个 key 不会存两条 | 决定是重放、冲突还是新建 |
| 生成正文 | 不生成 | 固定模板（`draft_body.py`） |
| 审计 | 提供写入通道 | 决定写 allowed、denied 还是 failed，什么时候写 |

## 2. 一次创建经过哪些环节

```
受控入口建立身份并组装对象（wiring.build_draft_session：--principal → TrustedIdentity；身份、住户、任务、转录共用一份 fixtures 快照）
  → 输入与角色检查（parse_create_progress_note_draft_input；family → ACCESS_DENIED）
    → 防重复提交判断（在 机构 + 主体 + 用例 + key 里查；已有记录：同内容 → 重放，不同内容 → IDEMPOTENCY_CONFLICT）
      → 读取并检查来源（按 AccessScope 重新读住户、任务、转录 → check_draft_sources：可见 → 关联 → 版本 → 已确认）
        → 确定性生成草稿正文（固定模板，正文和来源版本来自同一份通过检查的转录记录）
          → 原子保存（Draft、版本 1、防重复提交记录、成功审计放进同一个 DraftUnitOfWork 一起提交）
            → 返回创建结果（ProgressNoteDraftCreated；失败抛 ContractError，由 respond 包成 error_response）
```

**重放判断在重新读取来源之前**：同一个 key 已有记录时，不再去读新请求里的来源（契约 D3）。所以"同 key、不同内容"即使新内容指向看不到的转录，也只报 IDEMPOTENCY_CONFLICT，不透露别的。

## 3. 三组容易混的概念

### 3.1 一份已确认的转录怎样变成草稿

| 转录（fixtures，只读） | 草稿（SQLite，新写入） |
|---|---|
| TR-A01，当前版本 1，第 1 版有 STAFF-A1 的确认 | DRAFT-DB-0001，`status=draft`，`review_required=true`，草稿版本 1 |
| 第 1 版原文 | 正文：固定标题 + 来源信息 + 原文 SHA-256 + 原文逐字照录 |
| 任务 TASK-A01、住户 RES-A01 | 正文只写它们的 **ID**，不写任务标题或住户资料 |

正文不加诊断、推断、建议或原文没有的事实；任务是"要做的事"，不能被写成"已经做过的护理动作"，所以任务标题和说明都不进正文。

### 3.2 转录版本 vs 草稿版本

- **转录版本**（`transcript_version`）：转录被修改了几次。TR-A03 当前是第 2 版，只有第 1 版确认过 → 需要重新确认。请求里的 `expected_transcript_version` 必须等于当前版本，否则 VERSION_CONFLICT。
- **草稿版本**（`draft_version`）：草稿自己的版本。本步只创建第 1 版；以后人工修改才会有第 2 版（不在本步）。

### 3.3 key、指纹、正文哈希

| | 是什么 | 谁给 / 怎么算 | 用来做什么 |
|---|---|---|---|
| `idempotency_key` | 请求里的一个字符串 | 调用方自己起名，例如 `idem-A1-TR-A01-0001` | 标出"这是同一次创建的重试" |
| `request_fingerprint` | 请求内容的 SHA-256 | 第 04 步 `request_fingerprint()`：只看四个字段（住户、任务、转录、期望版本），**不含 key** | 同一个 key 再来时判断内容是否相同 |
| 转录原文 SHA-256 | 转录当前版本原文（UTF-8）的 SHA-256 | `draft_body.transcript_text_sha256` | 写进正文的来源信息里，以后可以拿原文重新算一遍核对"照录的是哪段原文" |

指纹存在防重复提交记录里，不出现在正文里；正文哈希只在正文里，不出现在对外响应里。对外响应的格式和第 04 步一样，不含正文和哈希。

## 4. 首次创建、重放、冲突

| 情况 | 判断依据 | 结果 | 新增业务记录 | 审计 |
|---|---|---|---|---|
| 首次创建 | 这个作用域里没有这个 key | 新的 draft_id，`is_replay=false` | Draft、版本、防重复提交记录各 +1 | allowed（随草稿事务提交） |
| 重放 | key 已有记录，指纹相同 | **第一次的结果**（draft_id、created_at、来源、版本都一样），只有 `is_replay=true` | 0 | allowed，resources 末尾有 `idempotent-replay` 标记：表示"不是第二次创建" |
| 冲突 | key 已有记录，指纹不同 | IDEMPOTENCY_CONFLICT（field idempotency_key） | 0 | denied |
| 另一个主体用了同样的 key | 作用域包含 principal_id | 互不影响，各自按自己的请求判断 | — | — |

**两个调用同时提交同一个 key**：两边都查过 key（都还没有），各自读来源、生成正文，然后提交。先提交的成功；后提交的那一次被数据库主键挡住（`IdempotencyKeyTaken`），它的整个事务已经撤销。service 在**新的读取边界**里读回那条已提交的记录，只读一次，再按指纹决定是重放还是冲突。不无限重试；只有主键冲突才这样处理，其他数据库错误一律是故障（DEPENDENCY_UNAVAILABLE）。

**重放的审计写不进去**：对外 DEPENDENCY_UNAVAILABLE，但已有的草稿不删除；之后再重放一次就能拿到原来的结果。

## 5. 四类记录一起提交或一起撤销

成功时，四类记录在同一个 DraftUnitOfWork 里提交：

1. DraftRecord（`status=draft`、`review_required=true`、`current_version=1`、`created_by` 来自身份、`created_at` 来自 Clock）
2. DraftVersionRecord（版本 1 的正文）
3. IdempotencyRecord（作用域、指纹、创建结果）
4. 成功审计（`AuditRecorder.draft_success_event` → `unit.add_success_audit`）

不设审核人。任何一步失败，四类都不留下（成功审计也随事务撤销）；已领取的 draft_id 不复用，所以编号可能有空号。

### 成功、拒绝、故障各留下什么

| 结果 | 例子 | Draft / 版本 / 防重复提交记录 | 审计 |
|---|---|---|---|
| 成功 | STAFF-A1 依据 TR-A01 v1 | +1 / +1 / +1 | 1 行 allowed，随草稿事务一起提交 |
| 重放 | 同一个请求再来一次 | +0 | 1 行 allowed（带重放标记） |
| 拒绝 | 未确认、版本过期、看不到、家属、冲突、格式不对 | +0 | 草稿事务结束后，经独立 AuditPort 写 1 行 denied |
| 故障 | 存储、仓库或防重复提交记录查询失败 | +0 | 草稿事务结束后，写 1 行 failed |
| 审计写不进去 | 拒绝或故障时审计也失败 | +0 | 0 行；对外 DEPENDENCY_UNAVAILABLE，原错误代码只留在内部原因里（第 08、09 步规则） |

## 6. 代码

| 文件 | 做什么 |
|---|---|
| `src/carekind_w8/services/create_draft.py` | `CreateDraftService.create_progress_note_draft(identity, request_id, request)`：构造函数注入 repositories、DraftStore、AuditRecorder、Clock；按上面的顺序检查、生成、保存；处理重放、冲突和提交时的 key 竞争 |
| `src/carekind_w8/services/draft_body.py` | `render_draft_body(transcript, source)`：固定模板正文；`transcript_text_sha256(text)` |
| `src/carekind_w8/access/audit.py` | 新增 `REPLAY_MARK` 和 `AuditRecorder.record_draft_replay`：重放的 allowed 审计带"不是第二次创建"标记；写不进去 → DEPENDENCY_UNAVAILABLE |
| `src/carekind_w8/wiring.py` | 新增 `DraftSession`、`build_draft_session(principal_id, store, ...)`：身份和住户、任务、转录共用一个 `JsonFixtureStore`；Draft 时间和审计时间用同一个 Clock；不创建 W7 |
| `src/carekind_w8/cli/draft_demo.py` | 课堂演示：`create`、`show`（只读取证视图，不是新的业务接口）、`fault` |

**复用，不重写**：输入解析（第 04 步）、角色和范围（`data_scope_for`）、来源检查（`check_draft_sources`）、SQL 事务（`SqliteDraftStore` 的 unit of work）、审计规则（`AuditRecorder.reject`、`abandon_draft_and_reject`、`draft_success_event`）、响应格式（`respond`）都是前几步的。

**依赖方向**：`create_draft.py`、`draft_body.py` 只导入标准库（`hashlib`、`dataclasses`、`collections.abc`）、domain、ports、access；不读文件、不写 SQL、不导入 adapters、W7 或 MCP（`tests/services/test_services_boundaries.py` 检查）。

**固定快照的限制**：转录的"当前版本"来自进程启动时读到的 JSON 快照。SQLite 事务只保护四类草稿记录，不保护 JSON；本步的竞争测试只针对防重复提交记录，**不代表解决了生产环境里转录被实时修改时的并发问题**（第 06 步 §7）。

## 7. 课堂演示

命令见 W8 README"运行第 10 步"。每次 `create` 都是一个新的进程，所以第二次运行就是"另一个进程重放"。

| # | 场景 | 结果 | 四类记录数变化 |
|---|---|---|---|
| 1 | STAFF-A1 依据 TR-A01 v1 创建 | 成功，DRAFT-DB-0001，`is_replay=false` | +1 / +1 / +1，审计 +1 |
| 2 | `show` 查看库里的草稿 | 正文、来源、状态、四类记录数、审计行 | 只读 |
| 3 | 同一个请求再运行一次 | 同一个 draft_id，`is_replay=true` | +0，审计 +1（带重放标记） |
| 4 | 同一个 key 换成 TR-A02 | IDEMPOTENCY_CONFLICT | +0，审计 +1 denied |
| 5 | TR-A02 未确认 / TR-A03 第 2 版需要重新确认 / 按旧版本 1 创建 | CONFIRMATION_REQUIRED / CONFIRMATION_REQUIRED / VERSION_CONFLICT（当前版本 2） | +0，审计各 +1 denied |
| 6 | STAFF-A1 创建 TR-A03（不是本人的任务）/ 家属创建 | RESOURCE_UNAVAILABLE / ACCESS_DENIED | +0，审计各 +1 denied |
| 7 | 新库里让"成功审计"或"写 Draft"这一步写不进去 | DEPENDENCY_UNAVAILABLE | +0，只有 1 行 failed |

故障只放在演示自己新建的目录里（装了触发器的新库），service 里没有测试后门。

## 8. 测试

| 文件 | 项数 | 验证什么 | 用什么 |
|---|---|---|---|
| `tests/drafts/test_minimal.py` | 2 | STAFF-A1 依据 TR-A01 v1 创建成功；TR-A02 未确认被拒绝 | 内存实现 + 固定时钟 |
| `tests/drafts/test_idempotency.py` | 7 | 同请求返回第一次的结果并带重放标记；重放不重新读来源；同 key 不同内容冲突且不读新来源；冲突不透露看不到的来源；不同主体隔离；提交时 key 已被另一个调用占用 → 重放或冲突 | 同上（竞争用 HookedStore 在查完 key 后插入另一次提交） |
| `tests/drafts/test_sources.py` | 8 | TR-A03 需要重新确认；按旧版本 VERSION_CONFLICT（带当前版本）；看不到的转录 RESOURCE_UNAVAILABLE；能看到但对不上；家属；伪造 confirmed / role / status / reviewer 等字段；布尔版本号；不是对象的请求；每种拒绝都没有业务写入、只有一行 denied | 同上 |
| `tests/drafts/test_body.py` | 6 | 模板逐行；哈希能用原文重新算出来；哈希不是指纹；模板部分不含任务标题和住户资料；确定性；来源和转录对不上时拒绝生成 | 同上 |
| `tests/drafts/test_failures.py` | 6 | 草稿事务里每个写入点失败四类都不留下、只有一行 failed；仓库故障；拒绝审计写不进去；已有草稿不受后来的故障影响；重放审计写不进去时草稿保留；回滚后编号不复用 | 内存实现的 fail_at |
| `tests/drafts/test_sqlite_integration.py` | 8 | 新进程读回；重启后重放和冲突；真实触发器故障没有半份草稿、只有 failed 审计；已有草稿不受影响；两个独立连接同请求竞争 → 一次新建一次重放；不同内容竞争 → 一次新建一次冲突；两个进程同请求竞争 | 真实 fixtures JSON（只读）+ 临时 SQLite |
| `tests/services/test_services_boundaries.py`（修改） | 3 | 新的两个 service 文件也只依赖 domain、ports、access；导入它们不加载 sqlite3、W7、MCP | 静态检查 + 子进程 |

不同内容竞争需要两个都能通过来源检查的请求；正式 fixtures 里只有 TR-A01 能通过，所以这一项在临时目录的 fixtures 副本里给 TR-A02 补了一条确认（不改 `fixtures/`）。

2026-12-14 实测：本步 `tests/drafts/` 37 项 `OK`；W8 全部 308 项 `OK (skipped=4)`。没有加载 W7 模型。

## 9. 已完成 / 未验证 / 留给后续

- **已完成**：createProgressNoteDraft service、固定模板正文、重放和冲突、提交时 key 竞争的处理、组装入口、课堂演示和上面的测试。
- **未验证**：生产环境里转录被实时修改时的并发（固定 JSON 快照的限制）；多于两个调用同时竞争；性能；只在 macOS arm64 + Python 3.12 上运行过。
- **留给后续**：MCP server；人工审核、确认、发布（本课程不在这里做）。
