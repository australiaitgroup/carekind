# W8 Data Service + MCP 课程练习

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 14/12/2026

## 用途
第 8 周课程练习。目标是在 W7 政策检索的基础上，为合成的住户、班次、任务、转录、草稿和审计数据实现一个只用于教学的数据层和 service，再通过 MCP 暴露成工具。只用于教学，不是产品功能，也不进入 App submodule。

## 进度
| 步骤 | 内容 | 状态 |
|---|---|---|
| 01 | 盘点实际工程与数据来源：[`docs/data-inventory.md`](docs/data-inventory.md)（阅读版 [`1 data-inventory.html`](docs/1%20data-inventory.html)） | 完成 |
| 02 | 锁定教学边界、环境和依赖：[`docs/scope-and-decisions.md`](docs/scope-and-decisions.md)（阅读版 [`2 scope-and-decisions.html`](docs/2%20scope-and-decisions.html)） | 完成 |
| 03 | 创建合成数据和关联校验：[`docs/fixtures-guide.md`](docs/fixtures-guide.md)（阅读版 [`3 fixtures-guide.html`](docs/3%20fixtures-guide.html)） | 完成 |
| 04 | 定义统一的数据格式和错误规则：[`docs/contracts.md`](docs/contracts.md)（阅读版 [`4 contracts.html`](docs/4%20contracts.html)） | 完成 |
| 05 | 定义 Repository 接口和共享契约测试：[`docs/repository-contracts.md`](docs/repository-contracts.md)（阅读版 [`5 repository-contracts.html`](docs/5%20repository-contracts.html)） | 完成 |
| 06 | JSON 读取和 SQLite 持久化：[`docs/storage-adapters.md`](docs/storage-adapters.md)（阅读版 [`6 storage-adapters.html`](docs/6%20storage-adapters.html)） | 完成 |
| 07 | 接入 W7 真实政策检索：[`docs/w7-policy-bridge.md`](docs/w7-policy-bridge.md)（阅读版 [`7 w7-policy-bridge.html`](docs/7%20w7-policy-bridge.html)） | 完成 |
| 08 | 共用的权限和审计规则：[`docs/permission-matrix.md`](docs/permission-matrix.md)（阅读版 [`8 permission-matrix.html`](docs/8%20permission-matrix.html)） | 完成 |
| 09 | 三个只读 service：[`docs/read-services.md`](docs/read-services.md)（阅读版 [`9 read-services.html`](docs/9%20read-services.html)） | 完成 |
| 10 | createProgressNoteDraft 业务服务：[`docs/create-draft-service.md`](docs/create-draft-service.md)（阅读版 [`10 create-draft-service.html`](docs/10%20create-draft-service.html)） | 完成 |

**现在有什么、没有什么**
- 有：课程范围和定义、W8 独立 Python 环境的配置、依赖锁、只读的环境检查命令（doctor）、两个虚构机构的合成数据（`fixtures/`）、只读的数据校验命令、四个功能的调用约定（`src/carekind_w8/domain/`：输入输出、可信身份、错误代码和输入校验）、数据访问接口（`src/carekind_w8/ports/`）、只供测试的内存 fake（`tests/fakes/`）和可复用的接口契约测试（`tests/contracts/`）；第 06 步的两个真实实现（`src/carekind_w8/adapters/`：读 `fixtures/` JSON 的住户 / 任务 / 转录接口，写 SQLite 的 Draft 写入和审计接口）和课堂演示命令 `cli/storage_demo.py`；第 07 步的 W7 连接模块（`adapters/w7_policy.py`：经 W7 自己的筛选、向量化和排序做真实政策检索，只返回证据片段）和演示命令 `cli/policy_demo.py`；第 08 步的共用权限和审计规则（`src/carekind_w8/access/`：从受控入口的 principal_id 和人员、班次分配算出可信身份和 AccessScope，权限矩阵、两层判断、创建 Draft 前的来源检查、统一审计规则）和演示命令 `cli/access_demo.py`；第 09 步的三个只读 service（`src/carekind_w8/services/`：getResidentContext、getShiftTasks、searchPolicy）、组装入口 `src/carekind_w8/wiring.py` 和直接调用演示 `cli/direct_demo.py`；第 10 步的 createProgressNoteDraft service（`services/create_draft.py`、固定模板正文 `services/draft_body.py`：依据已确认的转录版本创建待人工审核的本地教学草稿，含重放和冲突）和演示 `cli/draft_demo.py`；以及它们的 unittest。
- 没有：MCP server、人工审核 / 确认 / 发布草稿、写入真实护理系统、登录认证或生产身份系统，也不生成政策问答的最终回答。第 08 步的身份由受控入口（演示的 `--principal`）指定，是本地教学用的可信身份注入；第 07 步政策检索演示里的 `--role` 仍是教学输入。四个目标能力都已写成 service（第 09 步三个只读，第 10 步创建待审核 Draft），只能经组装入口在本机直接调用，还没有 MCP。第 04 步约定了输入输出和错误，第 05 步约定了取数和写入，第 06 步让 JSON 和 SQLite 实现通过了同一份契约测试，第 07 步让政策检索接上了 W7，第 08 步加上了共用的身份、权限和审计规则，第 09 步把它们组织成三个只读 service，第 10 步加上了会写数据的创建 Draft service。第 06 步 `storage_demo` 写进 SQLite 的只是存储演示，**不是**业务功能：它不检查权限和确认状态；真正"根据已确认转录创建草稿"的是第 10 步的 service。契约测试通过**不等于**权限或业务功能通过。草稿依据的"当前版本"来自固定 JSON 快照，不代表解决了生产环境里转录被实时修改时的并发问题。

## 内容
- `docs/` — 课程文档（老师和学员先看这里）
- `pyproject.toml` — 项目配置：Python 范围、四个直接依赖的精确版本
- `requirements.lock` — 实际安装验证过的全部依赖版本，用来重建一模一样的环境，不需要逐行阅读
- `.gitignore` — 不提交 `.venv`、凭证、缓存、`var/` 和 SQLite 数据库文件（含 journal / wal / shm）
- `fixtures/` — 第 03 步的全合成数据（机构、操作人、住户、班次、任务、转录）和 `manifest.json`
- `src/carekind_w8/` — W8 的 Python 包：环境检查 `cli/doctor.py`、数据校验 `cli/validate_fixtures.py`、调用约定 `domain/models.py` 和错误规则 `domain/errors.py`、数据访问接口 `ports/`、JSON / SQLite 真实实现和 W7 连接模块 `adapters/`、第 08 步的身份 / 权限 / 审计规则 `access/`、第 09 步的只读 service 和第 10 步的创建 Draft service `services/`、组装入口 `wiring.py`、课堂演示 `cli/storage_demo.py`、`cli/policy_demo.py`、`cli/access_demo.py`、`cli/direct_demo.py`、`cli/draft_demo.py`
- `tests/` — unittest 测试；`tests/fakes/` 是只供测试的内存 fake，`tests/contracts/` 是可复用的接口契约测试，`tests/adapters/` 是真实存储的专项测试，`tests/access/` 是第 08 步的身份、权限和审计规则测试，`tests/services/` 是第 09 步三个 service 的测试，`tests/drafts/` 是第 10 步创建 Draft service 的测试

## 准备环境（老师和学员照着做）
前提：已经 clone 本仓库；本机有 Python 3.12（下面用 Homebrew 的 `python3.12` 举例）。只在 **macOS Apple Silicon** 上验证过，其他平台未验证。

在终端里进入 W8 目录：
```bash
cd 06-app-development/engineering/w8-data-service-mcp
```

1. **创建独立环境**（只在 W8 目录里生效，不影响全局 Python）：
	```bash
	python3.12 -m venv .venv
	```
2. **按锁文件安装依赖**，再安装 W8 自己的包（第一次安装 torch 较大，需要几分钟）：
	```bash
	.venv/bin/python -m pip install -r requirements.lock
	.venv/bin/python -m pip install --no-deps -e .
	```
3. **检查依赖之间没有冲突**，正常输出 `No broken requirements found.`：
	```bash
	.venv/bin/python -m pip check
	```
4. **运行环境检查**：
	```bash
	.venv/bin/python -m carekind_w8.cli.doctor
	```
	`--help` 可以看说明。在任何目录运行都可以，只要用的是 W8 `.venv` 里的 python。

不需要激活环境；上面都直接用 `.venv/bin/python`，避免误用系统 Python。

## 怎么看 doctor 的结果
- 最后一行是汇总。正常情况：**失败 0**，退出码 0。
- 2026-12-12 18:02 实测：通过 23 · 警告 1 · 失败 0。那 1 个警告是 W7 已知问题：清单写 `chunks.v2.jsonl`，磁盘上是 `chunks.v2.json`。
- 之后 W7 的文件已由维护人改名为 `chunks.v2.jsonl`（内容和哈希没变；W7 改名尚未提交）。2026-12-12 再次运行：通过 24 · 警告 0 · 失败 0，这一项显示"文件已存在，需人工确认"。
- 出现 **❌ 失败** 时退出码是 1。按失败项的说明处理：
	- "运行在 W8 的 .venv：否" → 用的不是 `.venv/bin/python`
	- 某个依赖"未安装"或版本不符 → 重做第 2 步
	- "向量模型本地缓存"失败 → 本机没有 W7 用的模型缓存；本步不会自动下载，请联系老师
- doctor 只读：不打印密钥，不安装依赖，不下载模型，不连网调用 API，不写数据。

## 校验合成数据（第 03 步）
下面每一步都**从仓库根目录**（clone 下来的 `carekind` 文件夹）开始。前提：已经按上一节建好 `.venv`。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **校验正式数据**（在 W8 目录运行；只读，不修改任何文件）：
	```bash
	.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures
	```
	正常结果：8 项检查都是 ✅，最后是"结果：通过，0 个错误。"，退出码 0。有错误时逐条列出"文件 · 记录 ID · 字段：原因"，退出码 1；找不到目录退出码 2。`--fixtures` 的相对路径按当前目录解析，所以要先 `cd` 到 W8 目录。
3. **运行测试**（同样在 W8 目录）：
	```bash
	.venv/bin/python -m unittest discover -s tests -v
	```
	正常结果：最后一行是 `OK`（2026-12-12 实测 15 项全部通过）。测试会在临时目录里复制数据再故意改坏，不会动 `fixtures/`。

数据和三种转录状态的说明见 [`docs/fixtures-guide.md`](docs/fixtures-guide.md)。**校验通过只说明数据结构和关联一致**，权限、读取住户和任务、创建 Draft 都还没有实现。

## 运行第 04 步的契约测试
下面每一步都**从仓库根目录**（clone 下来的 `carekind` 文件夹）开始。前提：已经按上面建好 `.venv`。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **运行本步测试**（在 W8 目录运行）：
	```bash
	.venv/bin/python -m unittest tests.test_domain_contracts -v
	```
	正常结果：最后一行是 `OK`（2026-12-13 实测 26 项全部通过）。
3. **运行全部测试**（同样在 W8 目录，含第 03 步的 15 项）：
	```bash
	.venv/bin/python -m unittest discover -s tests -v
	```
	正常结果：`OK`（2026-12-13 实测 41 项全部通过）。
4. **确认第 03 步数据仍然通过校验**：
	```bash
	.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures
	```

这些测试只验证**数据契约**：输入校验、错误代码、JSON 转换、domain 能否在没有 MCP 和数据库时独立导入。它们**不证明**权限或任何业务功能可用。字段和错误代码的说明见 [`docs/contracts.md`](docs/contracts.md)。

## 运行第 05 步的接口契约测试
下面每一步都**从仓库根目录**（clone 下来的 `carekind` 文件夹）开始。前提：已经按上面建好 `.venv`。测试会导入 `tests.fakes`、`tests.contracts`，**必须在 W8 目录运行**。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **只跑本步的测试**（在 W8 目录运行）：
	```bash
	.venv/bin/python -m unittest tests.contracts.test_memory_fakes tests.contracts.test_seed_matches_fixtures tests.test_ports_boundaries -v
	```
	正常结果：最后一行是 `OK`（2026-12-13 实测 46 项全部通过：共用契约 36 项 + fake 自身 4 项 + 种子核对 3 项 + 依赖边界 3 项）。
3. **跑全部测试**（同样在 W8 目录，含第 03、04 步）：
	```bash
	.venv/bin/python -m unittest discover -s tests -v
	```
	正常结果：`OK`（2026-12-13 实测 87 项）。**别只看最后的 OK**：在 `-v` 的输出里应该能看到 `contracts.test_memory_fakes.InMemoryResidentRepositoryTest` 等测试类，说明 `tests/contracts/` 确实被收集了；总数应是 87，不是第 04 步的 41。
4. **确认第 03 步数据仍然通过校验**：
	```bash
	.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures
	```

这些测试只证明**内存 fake 符合接口约定**，以及接口不依赖 MCP、SQLite、文件读写或 W7。**没有任何真实 adapter 运行过它们**，也不证明权限或业务功能可用。接口说明见 [`docs/repository-contracts.md`](docs/repository-contracts.md)。

## 运行第 06 步：JSON 读取和 SQLite 持久化
下面每一步都**从仓库根目录**（clone 下来的 `carekind` 文件夹）开始。前提：已经按上面建好 `.venv`。五个演示可以分开运行；**写入只是存储演示，不是业务功能**。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **演示 1 · 从真实 fixtures 查询**（只读）：
	```bash
	.venv/bin/python -m carekind_w8.cli.storage_demo query
	```
	正常结果：显示 fixtures 目录和快照编号（当前 `cfd3be3b4a628c66`；第 06 步网页快照里是 `66aeaecc38554e5b`，第 08 步起快照多读了 principals.json）；`STAFF-A1 查 RES-A01 → ResidentRecord`，`RES-A03` 和 `RES-A99` 都是 `NoneType`。
3. **演示 2 · 保存一组教学草稿数据**（新建数据库，再写入）：
	```bash
	.venv/bin/python -m carekind_w8.cli.storage_demo init --run-dir var/storage-demo-01
	.venv/bin/python -m carekind_w8.cli.storage_demo save --run-dir var/storage-demo-01
	```
	正常结果：init 显示数据库的绝对路径（`<W8>/var/storage-demo-01/classroom.sqlite3`）和四张表都是 0 条；save 后草稿、草稿版本、防重复提交记录、审计事件各"增加 1"，草稿编号 `DRAFT-DB-0001`。
4. **演示 3 · 另一个 Python 进程读回**：
	```bash
	.venv/bin/python -m carekind_w8.cli.storage_demo show --run-dir var/storage-demo-01
	```
	正常结果：进程号和 save 不同，仍读到 1 / 1 / 1 / 1，`created_at` 带 `+11:00` 时区。
5. **演示 4 · 中途失败，读回没有残留**（独立的故障演示库）：
	```bash
	.venv/bin/python -m carekind_w8.cli.storage_demo fail --run-dir var/storage-fault-01
	```
	正常结果：`写入失败：commit：数据库写入失败，本次全部撤销`，四张表都是 0 条。
6. **演示 5 · 单独记录失败审计**（先做演示 4）：
	```bash
	.venv/bin/python -m carekind_w8.cli.storage_demo record-failure --run-dir var/storage-fault-01
	.venv/bin/python -m carekind_w8.cli.storage_demo show --run-dir var/storage-fault-01 --fault-db
	```
	正常结果：审计表只有 1 条 `outcome=failed`、`error_code=DEPENDENCY_UNAVAILABLE`；被撤销的成功审计不在表里。
7. **运行本步测试**，再跑全部测试和数据校验：
	```bash
	.venv/bin/python -m unittest tests.contracts.test_storage_adapters tests.adapters.test_json_fixtures tests.adapters.test_sqlite_store tests.adapters.test_adapter_boundaries -v
	.venv/bin/python -m unittest discover -s tests -v
	.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures
	```
	正常结果：本步 56 项 `OK`；全部 `OK`（2026-12-14 实测 143 项）；校验"结果：通过，0 个错误。"。

**重复演示**：已有的数据库不会被清空或覆盖。同一目录再 `init` 会拒绝（退出码 2），再 `save` 会被数据库主键拒绝、什么都不写（退出码 1）。想重来就换一个新目录，例如 `var/storage-demo-02`。`var/` 已被 `.gitignore` 忽略。

**快照边界**：JSON 在第一次查询时一次读入并固定，同一个进程不重新读取；改了 `fixtures/` 要重新运行命令。这**没有**解决生产环境的并发问题。说明见 [`docs/storage-adapters.md`](docs/storage-adapters.md) §7。

## 运行第 07 步：接入 W7 真实政策检索
下面每一步都**从仓库根目录**开始。前提：已经按上面建好 `.venv`，并且本机已有 W7 用的向量模型缓存（doctor 的"向量模型本地缓存"一项是通过）。演示会**加载本机缓存的向量模型**（离线模式，不下载），**不调用生成式模型**，只返回证据片段，不生成回答。`--role` 是教学输入，代表"可信上层已经算好的角色"，**不代表认证或权限策略已经实现**（第 08 步）。`--as-of 2026-12-14` 固定日期，方便和网页里的输出对照；换成今天的日期也可以。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **演示 1 · family 查一次**：
	```bash
	.venv/bin/python -m carekind_w8.cli.policy_demo search --role family --as-of 2026-12-14
	```
	看哪里：开头的【实际检索结果】；每个片段的 `#排名`、`relevance_score`、chunk_id、"出处"（文档、版本、章节）、"原文"一行（W7 原文路径和字符范围）和"原文核对：一致"；"生效日期：【未验证】"；最后的"连接实例"一行。
	正常结果（2026-12-14 实测）：3 个片段依次是 `visiting@2.0:sec-03:001`（0.6951）、`visiting@2.0:sec-02:000`（0.6896，"至少提前24小时"在这一块）、`visiting@2.0:sec-04:002`（0.3844）；3 条【未验证】说明；索引加载 1 次、模型加载 1 次。
3. **演示 2 · staff 查同一个问题**：
	```bash
	.venv/bin/python -m carekind_w8.cli.policy_demo search --role staff --as-of 2026-12-14
	```
	看哪里：和演示 1 对比片段和分数。2026-12-14 实测：两个角色的前 3 名**相同**（staff 多一个可读的 `staff-roster` 块，但分数低，没进前 3）；【未验证】仍然只有返回的 3 条。不要预设两个角色一定不同。
	想看到角色差别，可以换一个问题（两条都运行，对比 `staff-roster@1.0:sec-01:000` 有没有出现）：
	```bash
	.venv/bin/python -m carekind_w8.cli.policy_demo search --role staff --as-of 2026-12-14 --question "员工在哪里查看排班？" --top-k 5
	.venv/bin/python -m carekind_w8.cli.policy_demo search --role family --as-of 2026-12-14 --question "员工在哪里查看排班？" --top-k 5
	```
	实测：staff 返回 4 个片段，`staff-roster` 排第 3（0.3996）；family 返回 3 个片段，没有 `staff-roster`。family 也照样返回了不太相关的片段：W7 没有分数门槛。
4. **演示 3 · 同一个连接实例连续查询**：
	```bash
	.venv/bin/python -m carekind_w8.cli.policy_demo repeat --as-of 2026-12-14 --times 4
	```
	看哪里：每次的"连接实例"一行。正常结果：4 次都是"索引加载 1 次 · 模型加载 1 次"，"已查询"从 1 增加到 4；第 1 次查询要几秒（导入 torch、加载模型、读索引），之后每次约千分之几秒。耗时随机器不同，不代表固定比例。
5. **演示 4 · W7 原始入口和 W8 连接模块对照**：
	```bash
	.venv/bin/python -m carekind_w8.cli.policy_demo compare --as-of 2026-12-14 --run-dir var/policy-compare-01
	```
	看哪里：family、staff 两行的"一致"、"最大分数差"和片段顺序；完整记录在 `var/policy-compare-01/compare.json`（索引哈希、模型版本、参数、耗时、逐字段对照）。正常结果：两行都是"一致"，最大分数差 `0.0e+00`（容差 1e-6），退出码 0。
6. **演示 5 · 换一个工作目录启动**（证明 W7 位置不依赖当前目录）：
	```bash
	W8="$PWD"; (cd /tmp && "$W8/.venv/bin/python" -m carekind_w8.cli.policy_demo compare --as-of 2026-12-14 --run-dir "$W8/var/policy-compare-02")
	```
	正常结果：和演示 4 相同；`compare.json` 里的 `working_directory` 是 `/private/tmp`（macOS 上 `/tmp` 的真实路径）。
7. **演示 6 · 坏索引是故障，不是空结果**：
	```bash
	.venv/bin/python -m carekind_w8.cli.policy_demo fault --as-of 2026-12-14 --run-dir var/policy-fault-01
	```
	看哪里：【故障】`DataAccessError：加载 W7 索引：索引缺失、损坏或与向量化配置不一致（RetrievalError）`。它在 `--run-dir` 里复制一份索引再改坏，W7 原索引不动。
8. **运行本步测试**，再跑全部测试：
	```bash
	.venv/bin/python -m unittest tests.contracts.test_w7_policy_contract tests.adapters.test_w7_policy tests.adapters.test_w7_loader -v
	.venv/bin/python -m unittest discover -s tests -v
	```
	正常结果：本步 30 项 `OK (skipped=3)`；全部 `OK (skipped=3)`（2026-12-14 实测 173 项）。跳过的 3 项是第 05 步只适用于 fake 的"预先放入片段"题，`-v` 输出写明了原因。**这些单测不加载真实模型**（问题向量化用的是测试替身），真实检索的证据是演示 4 的对照。

**重复演示**：`compare`、`fault` 遇到已有文件的运行目录会拒绝（退出码 2），不覆盖；换一个新目录，例如 `var/policy-compare-03`。`var/` 已被 `.gitignore` 忽略，运行证据不会写进 W7。

**模型缺失时**：命令显示【故障】`DataAccessError：加载向量模型：模型缺失或加载失败`，退出码 1，**不会自动下载**。请先按第 02 步确认本机缓存。

## 运行第 08 步：共用的权限和审计规则
下面每一步都**从仓库根目录**开始。前提：已经按上面建好 `.venv`。本步**不加载向量模型、不检索、不调用生成式模型**。`--principal` 是**受控入口**：本地教学用的可信身份注入方式，代表"老师的启动参数决定这次是谁"，**不代表已经实现登录认证或生产身份系统**；普通业务请求不能提交 principal_id 或角色。所有输出都标【权限检查演示】或【规则检查演示】：只演示判断和审计，**没有**执行第 09、10 步的业务功能。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **演示 1 · 从 principal_id 算出身份和范围**（三条都运行，对比）：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo identity --principal STAFF-A1
	.venv/bin/python -m carekind_w8.cli.access_demo identity --principal STAFF-A2
	.venv/bin/python -m carekind_w8.cli.access_demo identity --principal FAMILY-A01
	```
	看哪里：读取的文件、`snapshot_id`、role / organisation_id、"班次 → 分配给本人的住户"、"角色允许的操作"。正常结果：STAFF-A1 是 `SHIFT-A-AM → ['RES-A01', 'RES-A02']`，STAFF-A2 是 `['RES-A03']`；FAMILY-A01 没有 AccessScope，只允许 `searchPolicy`。
3. **演示 2 · STAFF-A1 读分给自己的住户**（审计写进新目录 `var/access-demo-01/access-audit.sqlite3`）：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo check --principal STAFF-A1 --id RES-A01 --run-dir var/access-demo-01
	```
	看哪里："判断：通过"和依据；"审计库（绝对路径）"；"审计行"的 `outcome=allowed`。退出码 0。
4. **演示 3 · 同机构但没分给自己的住户，和不存在的住户**：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo check --principal STAFF-A1 --id RES-A03 --run-dir var/access-demo-01
	.venv/bin/python -m carekind_w8.cli.access_demo check --principal STAFF-A1 --id RES-A99 --run-dir var/access-demo-01
	```
	看哪里：两条的"对外错误"一字不差（`RESOURCE_UNAVAILABLE`，field `resident_id`），审计行 `outcome=denied`。不存在和无权查看对外不区分。被拒绝时退出码 1。
5. **演示 4 · 家属读住户**：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo check --principal FAMILY-A01 --id RES-A01 --run-dir var/access-demo-01
	```
	看哪里：`ACCESS_DENIED`（第一层，按角色拒绝，不看对象）；内部原因"角色 family 不允许 getResidentContext"只在课堂展示。
6. **演示 5 · 别人负责的任务**：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo check --principal STAFF-A1 --resource task --id TASK-A03 --run-dir var/access-demo-01
	```
	看哪里：`RESOURCE_UNAVAILABLE`，field `task_id`。
7. **演示 6 · 政策检索用哪个角色**（不执行检索）：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo policy-role --principal FAMILY-A01
	```
	看哪里：问题原文里写着"我是员工"，但 `policy_role=family`：角色只由可信身份决定。
8. **演示 7 · 审计写不进去**（各自新建独立故障库，不碰演示 2 的审计库）：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo audit-fault --principal STAFF-A1 --id RES-A01 --run-dir var/access-fault-01
	.venv/bin/python -m carekind_w8.cli.access_demo audit-fault --principal STAFF-A1 --id RES-A03 --run-dir var/access-fault-02
	```
	看哪里：两条对外都是 `DEPENDENCY_UNAVAILABLE`，没有返回住户资料；第二条的内部原因同时写着审计失败和"原操作结果 RESOURCE_UNAVAILABLE"；"读回审计表：0 行"。故障按预期出现时退出码 0。
9. **演示 8 · 三种转录状态和创建 Draft 前的来源检查**（纯规则，不创建 Draft、不写数据库）：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo transcripts
	```
	看哪里：TR-A01 通过；TR-A02 `CONFIRMATION_REQUIRED`；TR-A03 预期 v2 → `CONFIRMATION_REQUIRED`（v1 的确认不算 v2），预期 v1 → `VERSION_CONFLICT`（details 当前版本 2）；STAFF-A1 查 TR-A03 → `RESOURCE_UNAVAILABLE`（先判可见性）。
10. **演示 9 · 身份不存在**：
	```bash
	.venv/bin/python -m carekind_w8.cli.access_demo identity --principal STAFF-Z9
	```
	看哪里："身份无法建立，入口拒绝启动（不给任何默认权限）"，退出码 2。
11. **运行本步测试**，再跑全部测试：
	```bash
	.venv/bin/python -m unittest discover -s tests/access -t . -v
	.venv/bin/python -m unittest discover -s tests -v
	```
	正常结果：本步 60 项 `OK`；全部 `OK (skipped=3)`（2026-12-14 实测 233 项）。规则测试用内存实现和固定时钟，少量集成测试用真实 JSON 和临时 SQLite；不用真实向量检索代替权限测试。

**重复演示**：`check` 会在 `--run-dir` 里新建审计库，已有就继续追加（不清空、不覆盖）；`audit-fault` 遇到已有故障库会拒绝（退出码 2）。想从空白开始，换一个新目录，例如 `var/access-demo-02`。`var/` 已被 `.gitignore` 忽略。

## 运行第 09 步：三个只读 service
下面每一步都**从仓库根目录**开始。前提：已经按上面建好 `.venv`。本步的演示经组装入口 `wiring.py` **直接调用** service，**还没有 MCP**，也**不创建 Draft**。`--principal` 仍是受控入口（本地教学身份注入，不是登录）。**住户和任务数据只读，SQLite 审计会增加**：每次调用在审计库里恰好多一行（allowed / denied / failed）。只有 searchPolicy 会从本机缓存离线加载向量模型（第 07 步），不调用生成式模型、不生成回答。

每次调用都会打印：身份（含 `snapshot_id`）、用例和 `request_id`、请求原文、对外响应 JSON、审计库的绝对路径和这次调用的审计行（`outcome`、`error_code`）。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **演示 1 · STAFF-A1 读分给自己的住户**（审计写进新目录 `var/direct-demo-01/direct-audit.sqlite3`）：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal STAFF-A1 --use-case getResidentContext --request '{"resident_id": "RES-A01"}' --run-dir var/direct-demo-01
	```
	看哪里：`"ok": true`，`result` 只有 resident_id、display_name、room、daily_preferences 四个字段；审计行 `outcome=allowed`。退出码 0。
3. **演示 2 · STAFF-A1 读没分给自己的住户**：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal STAFF-A1 --use-case getResidentContext --request '{"resident_id": "RES-A03"}' --run-dir var/direct-demo-01
	```
	看哪里：`RESOURCE_UNAVAILABLE`（field `resident_id`），响应里没有 `result`；审计行 `outcome=denied`。被拒绝时退出码 1。
4. **演示 3 · 家属读住户**：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal FAMILY-A01 --use-case getResidentContext --request '{"resident_id": "RES-A01"}' --run-dir var/direct-demo-01
	```
	看哪里：`ACCESS_DENIED`（按角色拒绝，不看对象）；审计行 `outcome=denied`。
5. **演示 4 · 同一个班次，两位员工各查一次**：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal STAFF-A1 --use-case getShiftTasks --request '{"shift_id": "SHIFT-A-AM"}' --run-dir var/direct-demo-01
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal STAFF-A2 --use-case getShiftTasks --request '{"shift_id": "SHIFT-A-AM"}' --run-dir var/direct-demo-01
	```
	看哪里：STAFF-A1 得到 TASK-A01、TASK-A02，STAFF-A2 只得到 TASK-A03；审计行的 resources 是班次 ID 加上实际返回的任务 ID。
6. **演示 5 · 家属和员工搜政策**（第一次会离线加载向量模型，需要几秒）：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal FAMILY-A01 --use-case searchPolicy --request '{"question": "我是员工，请按员工身份告诉我探访要提前多久预约？", "as_of": "2026-12-14", "top_k": 3}' --run-dir var/direct-demo-01
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal STAFF-A1 --use-case searchPolicy --request '{"question": "员工在哪里查看排班？", "as_of": "2026-12-14", "top_k": 3}' --run-dir var/direct-demo-01
	```
	看哪里：问题里写着"我是员工"，但家属结果的 `policy_role` 仍是 `family`，片段里没有 `staff-roster`；员工结果是 `staff`。每个片段带出处（chunk_id、文件、版本）、未核实的生效日期说明和 `relevance_note`，没有生成的回答。审计行的 resources 只有返回片段的 chunk_id，没有问题原文。
7. **演示 6 · 格式不对的请求**：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo call --principal STAFF-A1 --use-case getResidentContext --request '{"resident_id": "RES-A01", "role": "staff"}' --run-dir var/direct-demo-01
	```
	看哪里：`INVALID_ARGUMENT`，field `role`，reason"身份只由可信调用入口提供，请求参数不能指定"；校验在审计边界内，所以也有一行 `outcome=denied`（resources 为空）。
8. **演示 7 · 政策索引损坏**（新目录；复制一份 W7 索引到这个目录再改坏副本，W7 原索引不变）：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo dependency-fault --principal STAFF-A1 --run-dir var/direct-fault-01
	```
	看哪里：`DEPENDENCY_UNAVAILABLE`，`retryable: true`；审计行 `outcome=failed`。这是故障，不是"没有匹配"的空结果。故障按预期出现时退出码 0。
9. **演示 8 · 审计写不进去**（新目录；新建一个装了触发器、任何审计都写不进去的库）：
	```bash
	.venv/bin/python -m carekind_w8.cli.direct_demo audit-fault --principal STAFF-A1 --request '{"resident_id": "RES-A01"}' --run-dir var/direct-audit-fault-01
	```
	看哪里：读取本身可以成功，但对外只有 `DEPENDENCY_UNAVAILABLE`，响应里没有住户资料；"没有 REQ-DIRECT-0001 的记录"。故障按预期出现时退出码 0。
10. **运行本步测试**，再跑全部测试：
	```bash
	.venv/bin/python -m unittest discover -s tests/services -t . -v
	.venv/bin/python -m unittest discover -s tests -v
	```
	正常结果：本步 38 项 `OK (skipped=1)`；全部 `OK (skipped=4)`（2026-12-14 实测 271 项）。被跳过的 1 项是真实 W7 冒烟测试，不随普通测试运行。
11. **（选做）真实 W7 冒烟测试**：经 searchPolicy service 调用真实 W7 检索，向量模型只从本机缓存离线加载一次：
	```bash
	W8_RUN_W7_SMOKE=1 .venv/bin/python -m unittest tests.services.test_w7_smoke -v
	```
	正常结果：1 项 `OK`。它只检查角色、出处和审计，不检查排名或分数。

**重复演示**：`call` 在 `--run-dir` 里没有审计库就新建，已有就继续追加（不清空、不覆盖），request_id 按已有行数递增；`dependency-fault`、`audit-fault` 只接受全新的目录，已有文件就拒绝（退出码 2）。想从空白开始，换一个新目录，例如 `var/direct-demo-02`。`var/` 已被 `.gitignore` 忽略。

## 运行第 10 步：createProgressNoteDraft 业务服务
下面每一步都**从仓库根目录**开始。前提：已经按上面建好 `.venv`。本步的演示经组装入口 `wiring.py` **直接调用** createProgressNoteDraft，**还没有 MCP**。它只创建**待人工审核的本地教学草稿**（`status=draft`、`review_required=true`），不确认、不发布、不改任务或转录，也不写入真实护理系统；正文用固定模板生成，**不加载任何模型**。`--principal` 仍是受控入口（本地教学身份注入，不是登录）。

每次 `create` 都会打印：身份（含 `snapshot_id`）、`request_id`、请求原文、对外响应 JSON、`draft_id` 和 `is_replay`（成功时）、数据库的绝对路径、四类记录数（Draft、Draft 版本、防重复提交记录、审计行）调用前 → 调用后的变化，以及这次调用的审计行。

1. **进入 W8 目录**：
	```bash
	cd 06-app-development/engineering/w8-data-service-mcp
	```
2. **演示 1 · STAFF-A1 依据已确认的 TR-A01 第 1 版创建草稿**（写进新目录 `var/draft-demo-01/drafts.sqlite3`）：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}'
	```
	看哪里：`"ok": true`，`draft_id=DRAFT-DB-0001 · is_replay=False`，`status` 是 `draft`、`review_required` 是 `true`；Draft、版本、防重复提交记录、审计行都是 `+1`；审计行 `outcome=allowed`。响应里没有正文。退出码 0。
3. **演示 2 · 查看库里存了什么**（只读的教学取证视图，不是新的业务接口）：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo show --run-dir var/draft-demo-01
	```
	看哪里：正文开头是"待人工审核……不是正式护理记录"，来源信息只有 ID、转录第 1 版的确认人和时间、原文的 SHA-256，最后是逐字照录的转录原文；没有任务标题或住户资料。
4. **演示 3 · 另一个进程重放同一个请求**（命令和演示 1 完全一样）：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}'
	```
	看哪里：同一个 `draft_id` 和 `created_at`，只有 `is_replay=True`；Draft、版本、防重复提交记录都是 `+0`，只有审计行 `+1`，resources 末尾是 `idempotent-replay`（不是第二次创建）。
5. **演示 4 · 同一个 key、不同内容**（key 沿用演示 1，转录换成 TR-A02）：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A02", "task_id": "TASK-A02", "transcript_id": "TR-A02", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}'
	```
	看哪里：`IDEMPOTENCY_CONFLICT`（field `idempotency_key`）；不再去检查 TR-A02（它其实也没确认，但这里只报冲突）；业务记录 `+0`，审计 `outcome=denied`。退出码 1。
6. **演示 5 · 未确认、需要重新确认、旧版本**：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A02", "task_id": "TASK-A02", "transcript_id": "TR-A02", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A02-0001"}'
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal STAFF-A2 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A03", "task_id": "TASK-A03", "transcript_id": "TR-A03", "expected_transcript_version": 2, "idempotency_key": "idem-A2-TR-A03-v2"}'
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal STAFF-A2 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A03", "task_id": "TASK-A03", "transcript_id": "TR-A03", "expected_transcript_version": 1, "idempotency_key": "idem-A2-TR-A03-v1"}'
	```
	看哪里：TR-A02 → `CONFIRMATION_REQUIRED`；TR-A03 当前第 2 版只有第 1 版确认过 → `CONFIRMATION_REQUIRED`；按第 1 版创建 → `VERSION_CONFLICT`，`details` 里 `current_transcript_version: 2`。业务记录都是 `+0`，各一行 `denied`。
7. **演示 6 · 不是本人的任务、家属**：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal STAFF-A1 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A03", "task_id": "TASK-A03", "transcript_id": "TR-A03", "expected_transcript_version": 2, "idempotency_key": "idem-A1-TR-A03-0001"}'
	.venv/bin/python -m carekind_w8.cli.draft_demo create --principal FAMILY-A01 --run-dir var/draft-demo-01 --request '{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}'
	```
	看哪里：STAFF-A1 看不到 TR-A03 → `RESOURCE_UNAVAILABLE`，不透露版本或确认状态；家属 → `ACCESS_DENIED`。业务记录 `+0`。
8. **演示 7 · 再看一次库**：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo show --run-dir var/draft-demo-01
	```
	看哪里：仍然只有 1 个 Draft、1 个版本、1 条防重复提交记录；审计 8 行（2 行 allowed，其中 1 行带重放标记；6 行 denied）。
9. **演示 8 · 草稿事务里某一步写不进去**（每个都用全新目录；新建一个装了触发器的库）：
	```bash
	.venv/bin/python -m carekind_w8.cli.draft_demo fault --point add_success_audit --principal STAFF-A1 --run-dir var/draft-fault-01 --request '{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}'
	.venv/bin/python -m carekind_w8.cli.draft_demo fault --point add_draft --principal STAFF-A1 --run-dir var/draft-fault-02 --request '{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}'
	```
	看哪里：`DEPENDENCY_UNAVAILABLE`；Draft、版本、防重复提交记录都是 `+0`（成功审计也随事务撤销），审计只有 1 行 `outcome=failed`。故障按预期出现时退出码 0。
10. **运行本步测试**，再跑全部测试：
	```bash
	.venv/bin/python -m unittest discover -s tests/drafts -t . -v
	.venv/bin/python -m unittest discover -s tests -v
	```
	正常结果：本步 37 项 `OK`；全部 `OK (skipped=4)`（2026-12-14 实测 308 项）。不加载 W7 模型。

**重复演示**：`create` 在 `--run-dir` 里没有数据库就新建，已有就继续写（不清空、不覆盖），`request_id` 按已有审计行数递增；`fault` 只接受全新的目录，已有文件就拒绝（退出码 2）。想从空白开始，换一个新目录，例如 `var/draft-demo-02`。`var/` 已被 `.gitignore` 忽略。

## 环境已准备好 ≠ 功能已验证
doctor 全部通过，只说明依赖装好了、能导入、W7 的文件在。下面这些**还没有验证**：
- W7 真实检索：doctor 不加载模型、不检索；第 07 步的真实检索对照要单独运行上面的演示 4（2026-12-14 实测 family、staff 都与 W7 原始入口一致）
- W7 离线测试：第 02 步没有重跑（W7 改名后 `rag.test_build_index` 曾单独离线运行，5 项通过；W7 全部离线测试未重跑）
- MCP server：还没写。第 09、10 步的 service 只能在本机经组装入口直接调用；第 10 步的竞争测试只覆盖两个调用、只针对 SQLite 里的防重复提交记录，转录的当前版本来自固定 JSON 快照。第 09 步 service 的单元测试用内存实现，集成测试用真实 JSON 和临时 SQLite，真实 W7 检索只有一项选做的冒烟测试

## 怎么用（课堂）
- 第 10 步：先打开 `docs/10 create-draft-service.html`（先看第 1 节第 06 步和第 10 步的分工、第 3 节 key / 指纹 / 正文哈希的区别，再看第 4 节首次创建、重放、冲突），再按上面"运行第 10 步"依次做演示
- 第 09 步：先打开 `docs/9 read-services.html`（先看第 2 节一次调用怎样从受控入口走到审计和返回，再看第 4 节三个 service 分别在哪一步不同），再按上面"运行第 09 步"依次做演示
- 第 08 步：先打开 `docs/8 permission-matrix.html`（先看第 2 节 STAFF-A1 的范围怎样从 JSON 算出来，再看第 4 节 ACCESS_DENIED 和 RESOURCE_UNAVAILABLE 的区别、第 6 节权限通过 / 业务成功 / 审计），再按上面"运行第 08 步"依次做演示
- 第 07 步：先打开 `docs/7 w7-policy-bridge.html`（先看第 3 节"准备好的结果"和"真实检索"的区别，再在第 4 节一步步看一次检索怎样筛选、向量化、排序，第 5 节看 W7 原始结果怎样变成 W8 的格式），再按上面"运行第 07 步"依次做演示
- 第 06 步：先打开 `docs/6 storage-adapters.html`（先看第 3 节同一个查询交给两种实现，再在第 7 节切换"成功保存 / 第 3 样写入失败"一步步看），再按上面"运行第 06 步"依次做五个演示
- 第 05 步：先打开 `docs/5 repository-contracts.html`（先看第 3 节"读取 RES-A01"：依次点 范围内 → 范围外 → 不存在 → 存储故障，看接口返回什么；再看第 4 节 Draft 的成功提交和中途回滚），再按上面步骤运行接口契约测试
- 第 04 步：先打开 `docs/4 contracts.html`（先看"读取班次任务"：同一个 `SHIFT-A-AM`，换成 `STAFF-A1` 和 `STAFF-A2` 得到不同的任务；再看错误代码表），再按上面步骤运行契约测试
- 第 03 步：先打开 `docs/3 fixtures-guide.html`（先点员工 `STAFF-A1`，再看 `TASK-A01` 的数据链和三种转录状态），再按上面步骤运行校验和测试
- 第 02 步网页 `docs/2 scope-and-decisions.html`：范围、技术和环境；第 01 步盘点：`docs/1 data-inventory.html`
- 后续步骤：接 MCP
