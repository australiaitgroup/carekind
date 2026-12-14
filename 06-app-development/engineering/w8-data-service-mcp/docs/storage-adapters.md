# W8 第 06 步：JSON 读取和 SQLite 持久化

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 14/12/2026

> 本步给第 05 步的数据访问接口写了**两种真实实现**：从 fixtures 的 JSON 文件读取住户、班次、任务和转录；把 Draft、版本、防重复提交记录和审计保存进本地 SQLite。两者都跑过第 05 步的共用契约测试。
> 本步**没有**写 W7 bridge、业务 service、权限策略、MCP 或 CLI 客户端。写入演示只是存储操作示范，不是"根据已确认转录创建草稿"的业务功能。
> 网页阅读版：[`6 storage-adapters.html`](6%20storage-adapters.html)。

## 1. 在整条链里的位置

```
终端 / MCP（第 13–15 步，未做）
  → 业务 service（第 09–10 步，未做）：判断权限、确认状态、版本，组装 Draft
    → 数据访问接口 ports/（第 05 步，已有）
      → 内存 fake（第 05 步，只在测试里）
      → JSON 读取 + SQLite 写入（本步）
      → W7 政策检索 bridge（第 07 步，未做）
```

接口（`ports/interfaces.py`）一个字都没改。service 以后只认接口，不知道数据来自内存、JSON 还是 SQLite。

## 2. 同一个接口，三种实现对照

以 `ResidentRepository.get_resident("RES-A01", A1 的范围)` 为例：

| | 内存 fake（第 05 步） | JSON 实现（本步） |
|---|---|---|
| 数据从哪来 | 测试把 `seed.py` 里的记录对象直接传给构造参数 | 读 `fixtures/residents.json` 等真实文件 |
| 什么时候读 | 不读文件 | 第一次查询时（或启动代码调用 `load()`）读全部文件，之后不再读 |
| 返回 | `ResidentRecord` 或 `None` | 同样的 `ResidentRecord` 或 `None` |
| 范围过滤 | `AccessScope.includes_resident` | 同一个 `AccessScope.includes_resident` |
| 故障 | 构造参数 `unavailable=True` | 文件缺失、JSON 损坏、数据无效 → `DataAccessError` |

写入侧同理：`InMemoryDraftStore`（第 05 步）和 `SqliteDraftStore`（本步）都实现 `DraftStore` + `AuditPort`，共用同一组契约测试。

## 3. 记录、JSON 字段、SQLite 表的对应

| records.py 记录 | JSON（读） | SQLite（写） |
|---|---|---|
| `ResidentRecord` | `residents.json` 每一项，字段同名 | — |
| `ShiftRecord` | `shifts.json` 的 `shift_id`、`organisation_id`、`name`、`starts_at`、`ends_at`；`assignments` 不进记录（分配范围由上层经 `AccessScope` 传入） | — |
| `TaskRecord` | `tasks.json` 每一项，字段同名 | — |
| `TranscriptRecord` + `TranscriptVersion` + `TranscriptConfirmation` | `transcripts.json`：全部 `versions`、全部 `confirmations` 原样保留 | — |
| `DraftRecord` | — | `drafts`：`source` 拆成 `source_transcript_id` 等四列 |
| `DraftVersionRecord` | — | `draft_versions`，主键 `(draft_id, draft_version)` |
| `IdempotencyRecord` | — | `idempotency_records`：作用域四列是主键；创建结果拆成 `result_*` 列 |
| `AuditEvent` | — | `audit_events`：成功审计和拒绝 / 失败审计同一张表，`resource_ids` 存 JSON 数组文本 |
| （Draft ID 序号） | — | `draft_id_sequence`：只用来分配 ID |

`organisations.json`、`principals.json` 本步不读：机构和分配范围由可信上层算好后经 `AccessScope` 传入（计算规则在第 08 步）。14/12/2026 第 08 步更新：同一份固定快照现在也读 `principals.json` 和 `shifts.json` 的 `assignments`，供 `JsonPersonnelSource` 算出身份和范围；本节的住户、任务、转录读取不变。

## 4. JSON 读取：从文本到记录

代码：`src/carekind_w8/adapters/json_fixtures.py`（读文件、快照、三个 repository）、`json_parsing.py`（逐字段检查和转换）。

1. **文件位置来自受控配置**：启动代码传入目录，默认是 W8 的 `fixtures/`（从代码文件位置推算，不依赖当前目录）。文件名是固定常量。查询参数只有 ID，不能指定路径：`get_resident("../manifest.json", …)` 只会得到 `None`。
2. **一次读全部**：`manifest.json`、`residents.json`、`shifts.json`、`tasks.json`、`transcripts.json` 一起读，任何一个出问题都不产生快照。所以住户、任务、转录来自同一次读取。
3. **逐字段检查**：顶层必须是列表；字符串非空；偏好是字符串列表；版本号是 ≥ 1 的整数（`true` 不算）；时间必须带时区；ID 不能重复；`current_version` 和确认记录必须指向已有版本；`manifest.synthetic` 必须是 `true`（只读合成数据）。
4. **转换成记录**：每项变成 frozen dataclass，列表变 tuple，时间变带时区的 `datetime`。调用者拿到的是不可变记录，拿不到原始字典。
5. **按范围返回**：用 `AccessScope.includes_*`（第 05 步唯一的"在范围内"定义）过滤；单个不存在或范围外返回 `None`，列表没有结果返回空 tuple。转录不判断"能不能创建草稿"。
6. **出错**：文件缺失、JSON 损坏、数据无效都抛 `DataAccessError`，原因只写文件名、记录 ID 和字段名，不写内容。读取失败不缓存，下次查询会重新尝试。

## 5. SQLite 写入：四类数据一起成功或一起撤销

代码：`src/carekind_w8/adapters/sqlite_store.py`（建库、写入、读回）、`sqlite_schema.py`（表结构、行和记录的转换）。只用标准库 `sqlite3`，没有新增依赖；全部 SQL 参数化。

- **建库**：`create_database(路径)` 只在文件不存在时新建；已有文件抛 `FileExistsError`，不清空、不覆盖。`SqliteDraftStore` 只打开已建好的库（检查表结构版本）。
- **一次保存**：unit of work 先把四类写入暂存在内存；`commit()` 用一个 `BEGIN IMMEDIATE` 事务依次插入 Draft → 版本 → 防重复提交记录 → 成功审计，全部成功才 `COMMIT`，任何一步失败就 `ROLLBACK`。没有 `commit` 就离开 `with`，数据库根本没被写过。
- **约束**：`drafts.status` 只能是 `draft`、`review_required` 只能是 1；每份 Draft 必须有它的当前版本（延迟外键，在 COMMIT 时检查）；版本、防重复提交记录都外键指向 Draft；审计 `outcome=allowed` 时不能有错误代码，`denied`/`failed` 时必须有。
- **防重复提交**：`idempotency_records` 的主键 = 机构 + 主体 + 用例 + key。两个连接同时提交同一作用域时，后到的插入违反主键，整个事务回滚，抛 `IdempotencyKeyTaken`。这是数据库约束兜底，不是"先查询再写入"。同 key 同内容返回旧结果、不同内容报 `IDEMPOTENCY_CONFLICT`，由后续 service 处理，本步没有实现。
- **Draft ID 不重用**：`next_draft_id()` 在 `draft_id_sequence`（AUTOINCREMENT）插一行并立即提交，所以 ID 所在事务回滚后号码也不会再分配（会"跳号"）。
- **独立审计**：拒绝 / 失败审计走 `record()`，用自己的短事务写入，和 Draft 事务分开；写入失败抛 `DataAccessError`，不静默忽略。
- **时间和时区**：存 ISO 8601 文本并保留偏移（`2026-12-11T16:00:00+11:00`），读回后时区不变。来源转录和版本、创建结果的字段全部按列保存。
- **读回**：`read_database(路径)` 用只读连接（`mode=ro`）读出四类数据，给测试和课堂演示看，不是接口的一部分。

## 6. 为什么内存数据会消失，SQLite 数据还在

内存 fake 的数据在 Python 进程的字典里，进程一结束就没了。SQLite 的 `COMMIT` 把数据写进磁盘上的 `.sqlite3` 文件；进程退出后，另一个进程用新连接打开同一个文件还能读到。测试 `test_another_process_reads_the_saved_rows` 和演示 3 都是用**另一个进程**读回的。

## 7. 版本时间差：本课采用"固定快照"（处理第 05 步 §11 第 1 条）

问题：创建 Draft 时，service 先读转录、检查版本和确认，再写 SQLite。转录在 JSON 里，Draft 在 SQLite 里，**一个 SQLite 事务保护不了 JSON 文件**。

本课的教学边界：

1. JSON 在第一次查询时（演示入口在启动时主动 `load()`）整体读入，形成一份**快照**，记下每个文件的 SHA-256 和快照编号 `snapshot_id`（第 06 步时：`66aeaecc38554e5b`；14/12/2026 第 08 步起快照多读 `principals.json`，fixtures 没改，编号变为 `cfd3be3b4a628c66`，见 [permission-matrix.md](permission-matrix.md) §7）。
2. 同一个进程只用这一份快照，不重新加载。**"当前版本"指这份快照里的 `current_version`**。
3. 演示期间不修改 `fixtures/`。修改后要重新启动进程，才会读到新内容（快照编号也会变）。`snapshot.changed_files()` 可以发现磁盘上的文件变了，但不会自动更新快照。

对应的测试：`FixedSnapshotTest`。在快照读入后改写 `transcripts.json`（TR-A03 加第 3 版）：同一个 store 仍返回版本 2，`changed_files()` 报出 `transcripts.json`；新建 store（"重启"）才返回版本 3，快照编号不同。

**这没有解决生产环境的并发问题**：如果允许多人实时修改转录，快照可能已经过时。生产系统需要把转录和 Draft 放在同一个事务能保护的存储里，或在提交时用版本条件写入等办法。本步也**没有**"提交前再读一次 JSON"，因为那样只是把时间差缩短，不能消除。后续 service 仍要按快照里的版本和确认记录做检查。

## 8. 测试

### 8.1 共用契约测试（第 05 步的断言，一条没复制）

`tests/contracts/test_storage_adapters.py` 只实现工厂方法：

- JSON：把种子记录写成临时目录里的 JSON 文件，adapter 真的去读；`unavailable=True` 时删掉对应文件。
- SQLite：在临时目录新建数据库；`fail_at` 用触发器或改表名，在真实事务里制造失败。

| 测试类 | 共用契约 | 结果 |
|---|---|---|
| `JsonResidentRepositoryTest` | `ResidentRepositoryContract` | 6 项通过 |
| `JsonTaskRepositoryTest` | `TaskRepositoryContract` | 7 项通过 |
| `JsonTranscriptRepositoryTest` | `TranscriptRepositoryContract` | 4 项通过 |
| `SqliteDraftUnitOfWorkTest` | `DraftUnitOfWorkContract` | 12 项通过 |
| `SqliteAuditPortTest` | `AuditPortContract` | 3 项通过 |
| — | `PolicySearchContract` | 不适用，第 07 步 |

### 8.2 故障注入怎么对应（都在 `tests/adapters/support.py`，真实实现里没有故障开关）

| 契约里的故障点 | 在真实 SQLite 里的做法 | 和 fake 的差别 |
|---|---|---|
| `add_draft` / `add_draft_version` / `add_idempotency_record` | 对应表 `BEFORE INSERT` 触发器 `RAISE(ABORT)` | 真实实现在 commit 时才插入，所以失败出现在 commit，不是 `add_*` 调用时。契约只要求"抛错且什么都没留下"，照样适用 |
| `commit_midway` | `draft_versions` 的 `AFTER INSERT` 触发器：Draft 和版本都已插入事务后中断 | — |
| `add_success_audit` | `audit_events` 触发器，只拦 `outcome='allowed'` | 失败审计仍能写入，所以"回滚后记录失败审计"可以验证 |
| `record_audit` | `audit_events` 触发器，只拦非 `allowed` | — |
| `find_idempotency_record` | 把 `idempotency_records` 改名，查询失败 | — |

触发器抛的是约束类错误。为了不把它误当成"key 已被占用"，代码只把**主键 / 唯一约束**冲突转成 `IdempotencyKeyTaken`，其他一律是 `DataAccessError`。

### 8.3 真实存储特有的测试（`tests/adapters/`）

| 测试 | 证明什么 |
|---|---|
| `test_json_fixtures.py`（11 项） | 正式 fixtures 读出的记录与种子一致；文件缺失（逐个文件）、目录缺失、JSON 损坏、7 种无效数据都报 `DataAccessError`，说明里有文件 / ID / 字段，没有正文；读取失败不缓存；固定快照边界；ID 不被当成路径 |
| `test_sqlite_store.py`（11 项） | 已有文件不被覆盖；新连接和**独立进程**读回相同记录和时区；5 个故障点后四张表都是 0 行（直接数行，不经 adapter）；回滚后能保存失败审计；重新打开后 ID 不重用；两个连接交错提交、两个线程同时提交（5 轮）都只有一份；绕过 adapter 直接写 SQL 也会被数据库约束拒绝 |
| `test_adapter_boundaries.py`（2 项） | adapters 只用标准库、domain、ports；domain 和 ports 不反过来依赖 adapters |

### 8.4 测试真的在检查吗：变异检查

故意改坏 8 处，再跑本步测试，8 处都被抓到，检查完已恢复：JSON 不看范围、每次查询重新读文件、文件缺失当空列表、时间不检查时区、SQLite 不用事务、任何约束失败都当 key 被占用、防重复查询不看用例、独立审计失败被吞掉。

## 9. 课堂演示

见 W8 README"运行第 06 步"一节（从仓库根目录 `cd` 开始的完整命令）。五个演示可以分开运行：

| 演示 | 命令（在 W8 目录） | 看到什么算成功 |
|---|---|---|
| 1 查询住户 | `.venv/bin/python -m carekind_w8.cli.storage_demo query` | RES-A01 → `ResidentRecord`；RES-A03、RES-A99 → `NoneType`；显示快照编号 |
| 2 保存 | 先 `init --run-dir var/storage-demo-01`，再 `save --run-dir var/storage-demo-01` | 显示数据库绝对路径；四类各"增加 1" |
| 3 退出后读回 | `show --run-dir var/storage-demo-01` | 进程号和 save 时不同；四类各 1 条，created_at 带时区 |
| 4 中途失败 | `fail --run-dir var/storage-fault-01` | "写入失败……全部撤销"；四类都是 0 |
| 5 独立失败审计 | `record-failure --run-dir var/storage-fault-01` | 审计里只有 `outcome=failed`，没有被撤销的 `allowed` |

重复 `save` 同一个库：数据库主键拒绝，什么都不写（退出码 1）。重复 `init` 同一个目录：拒绝，不覆盖（退出码 2）。重演请换新目录。`var/` 已在 `.gitignore` 里，不会提交。

## 10. 运行结果（14/12/2026 13:43 AEDT，课程维护人的电脑）

- `unittest discover -s tests -v`：**143 项全部通过**（第 05 步时 87 项 + 本步 56 项：共用契约 32 + JSON 11 + SQLite 11 + 依赖边界 2）
- `validate_fixtures --fixtures fixtures`：通过，0 个错误
- 五个演示按第 9 节顺序实际运行一遍，输出与第 9 节一致；运行后删除了演示目录，老师可以从空目录开始

## 11. 已实现 / 未实现 / 限制

**已实现**：JSON 读取三个 repository；SQLite 的 DraftStore、DraftUnitOfWork、AuditPort；固定快照边界和检查；课堂演示命令。

**未实现**：W7 bridge（第 07 步）；业务 service（判断确认状态、版本、同 key 重放 / 冲突）；权限策略和 AccessScope 的计算（第 08 步）；MCP、CLI 客户端。没有"根据已确认转录创建草稿"的业务功能。

**限制**：
- 固定快照不解决多人实时修改转录的并发问题（第 7 节）。
- 并发只测了同一台机器上的两个连接 / 两个线程，没有测多台机器、网络文件系统或断电。
- SQLite 用默认的 rollback journal 模式，没有调 WAL、同步级别等。
- 只在 macOS Apple Silicon + Python 3.12 + SQLite 3.55.0 上运行过。

## 12. 下一步

第 07 步：W7 bridge，实现 `PolicySearchPort`，运行 `assert_policy_result_invariants` 和检索故障项。本步没有提前实现。
