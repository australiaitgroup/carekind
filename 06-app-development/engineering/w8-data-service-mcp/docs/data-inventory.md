# W8 数据盘点：实际工程与数据来源

Owner: {{TBD: W8 课程练习 Owner}} · Status: Draft · Last reviewed: 12/12/2026

> W8 第 01 步的只读调查结果。本步没有实现数据层、service 或 MCP，没有调用模型，也没有安装依赖。
> 所有"已有"的结论都附了可以打开的文件位置。"文件存在"和"已经运行过"分开写：运行证据单独列出。
> 文中链接是相对本文件的路径。

---

## 1. 检查范围和工程起点

### 1.1 工程起点（本次实际检查）
| 项目 | 结果 |
|---|---|
| 检查日期 | 12/12/2026 |
| 仓库 | `/Users/yibeiou/dev/GitHub/carekind`（meta repo） |
| 远端 | `origin` = `https://github.com/australiaitgroup/carekind.git`。仓库根目录 `CLAUDE.md` 的 clone 命令写的是 `Metatree-AI-Lab/carekind`，两者不一致。**后续处理（12/12/2026，分支 `lesson/w8`）**：根目录 `CLAUDE.md` 和 `README.md` 的下载说明已改为 `git clone https://github.com/australiaitgroup/carekind.git`，并写明普通 clone 不下载 App submodule、只有有权限的人才初始化。Git `origin`、`.gitmodules` 和 App 私有仓库地址都没有改 |
| 分支 | `lesson/w7`。与 `origin/lesson/w7` 相比领先 0、落后 0 |
| 当前提交 | `e093ae8e5f7f8769ee8afe7eef46b8ea589c37e9`（docs(w7-policy-rag): update course docs and changelog） |
| 未提交改动 | 检查开始时 `git status --short` 没有输出，工作区干净。本步新增的文件见本步的 changelog 条目 |
| App submodule | `06-app-development/app` 已检出 `e1d1888`，与 meta repo 记录的指针一致（`git submodule status` 行首没有 `+` 或 `-`）。submodule 工作区没有改动。远端是 `git@github.com:Metatree-AI-Lab/carekind-app.git`。本步没有更新 submodule |
| 本机 Python | `python3` 是 `/opt/homebrew` 的 3.15.3，没有装 `openai`。另有 miniconda 3.13.11，装了 `openai` 2.21.0，但没有装 `sentence-transformers`。本步没有安装任何依赖 |

### 1.2 检查过的位置
- 规则与上下文文档：
  - 根目录 `AGENTS.md`、`CLAUDE.md`
  - `rules/00`、`01`、`05`
  - `06-app-development/` 和 `engineering/` 的 `CLAUDE.md`
  - `w7-policy-rag/` 及其各子目录的 `CLAUDE.md`
- W7 工程：`06-app-development/engineering/w7-policy-rag/` 下全部文件，包括：
  - corpus、artifacts、rag、candidates、eval、runs、reports 各目录
  - `.env`：只确认文件存在、已被 `.gitignore:2` 忽略，没有读取内容
- App submodule：`06-app-development/app/` 下全部文件（`find` 列出全部 40 个文件）
- 产品与安全设计文档：
  - [`docs/PRD.md`](../../../../docs/PRD.md) §6.2、§6.3、§10
  - [`docs/prds/2026-10-04-shift-capture-and-resident-records.md`](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md) §4、§7
  - [`04-security/data-classification-and-retention.md`](../../../../04-security/data-classification-and-retention.md)
  - [`06-app-development/product/product-roadmap.md`](../../../product/product-roadmap.md)
- W3/W4 线索：在仓库内搜索 `W3`、`W4`、`week 3/4`、`第 3/4 周`、`w3-`、`w4-` 和 `MVP`，范围是 `.md`、`.json`、`.py` 文件，不含法律原文库。

### 1.3 没有检查的位置
- 仓库上级目录 `/Users/yibeiou/dev/GitHub/` 下还有 `Curriculum`、`carekind-w7-snapshots` 等目录。它们不在本仓库内，也没有被仓库文件明确引用，所以没有检查。
- 本步没有访问 GitHub 上的其他仓库或分支。
- 以上位置是否存在相关代码，本文不下结论。

### 1.4 本次实际检查与旧文档描述的区别
| 旧文档的描述 | 本次实际检查结果 |
|---|---|
| [`app/CLAUDE.md`](../../../app/CLAUDE.md)："只有架构骨架和各功能模块的文档，没有可运行的代码" | **一致**。submodule 里只有 README/CLAUDE/AGENTS、`.editorconfig`、`.gitignore`、`.githooks/pre-commit`、`.claude/settings.json` 和两个检查脚本，没有业务代码、schema、持久化文件或测试 |
| [`artifacts/CLAUDE.md`](../../w7-policy-rag/artifacts/CLAUDE.md)、`chunks.v2.manifest.json`、`index.v2/manifest.json`、`rag/build_index.py` 都写切块产物是 `artifacts/chunks.v2.jsonl` | **不一致**。磁盘和 git 里的文件名是 [`artifacts/chunks.v2.json`](../../w7-policy-rag/artifacts/chunks.v2.json)，`chunks.v2.jsonl` 不存在。内容仍是 JSONL，sha256 `f9bc6300…ef16d` 与 manifest 记录的输出哈希一致。本次范围内没有找到改名记录 |
| 2026-12-07 的 changelog（W7 第 14 步）："离线测试共 69 项 + eval/test_checks 通过" | **本次没有复现**。用 miniconda Python 运行，69 项中 65 项通过，`rag.test_build_index` 有 4 项失败（1 failure + 3 errors），原因都是找不到 `artifacts/chunks.v2.jsonl`。用 `/opt/homebrew` Python 运行时，另有 3 个测试模块因缺 `openai` 无法导入。`eval/test_checks` 8 项通过 |
| 产品路线图把 MVP 写在"Now（原型 → MVP，2026 Q4 – 2027 Q1）"，Shift PRD 写模式 A 为 MVP | 这些只是计划。**本次范围内没有找到** W3/W4 的可运行 MVP，也没有找到指向它的路径。唯一相关的字样是 Shift PRD §11 的"第 3 周起：加入交接摘要"，指的是上线计划里的周次，不是课程周 |

---

## 2. 数据总览

当前状态的取值：已有实现或数据 / 仅有设计文档 / 本次范围内未找到 / 尚未验证。

| 数据类别 | 当前状态 | 实际位置 | W8 的处理建议 |
|---|---|---|---|
| Resident（住户） | 仅有设计文档 | [PRD §6.2 实体表](../../../../docs/PRD.md#L194)、[Shift PRD §4.4](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md#L132)；App 的 [`records`](../../../app/src/domain/records/CLAUDE.md)、[`attribution`](../../../app/src/domain/attribution/CLAUDE.md) 模块只有文档 | 新建全合成夹具（假名、假房号），字段取 PRD 实体表中 W8 用得到的最小子集 |
| Shift / Task（班次 / 任务） | Shift：仅有设计文档。Task：**本次范围内未找到** | [PRD §6.2 `ShiftSession`](../../../../docs/PRD.md#L196)、[§6.3 状态机](../../../../docs/PRD.md#L206)、[`shift-session`](../../../app/src/domain/shift-session/CLAUDE.md) 模块文档 | Shift 新建合成夹具。Task 的含义需要先和老师确认，再决定是否建模，因为 PRD 实体表里没有 Task |
| Policy corpus / chunks / index | **已有实现或数据**（W7 教学，合成）。部分**尚未验证**：建索引测试当前有 4 项失败 | [`w7-policy-rag/corpus/`](../../w7-policy-rag/corpus/)、[`artifacts/`](../../w7-policy-rag/artifacts/)、[`rag/`](../../w7-policy-rag/rag/)；运行证据见 [`runs/retrieval-demo-001`](../../w7-policy-rag/runs/retrieval-demo-001/retrieval.json)、[`runs/rag-v1-001`](../../w7-policy-rag/runs/rag-v1-001/summary.json) | 只读复用 W7 的产物和 `retrieve()`。先处理 `chunks.v2.json` / `.jsonl` 文件名不一致，并在可用环境里重跑测试 |
| Transcript / confirmation（转写 / 确认） | 仅有设计文档。"已确认转写"这个对象**本次范围内未找到** | [PRD §6.2 `Segment`](../../../../docs/PRD.md#L197)（字段里有"转写"）；确认动作写在 Draft → Record 上（[§6.3](../../../../docs/PRD.md#L221)）；[数据保留表](../../../../04-security/data-classification-and-retention.md#L16)写"转写确认后" | 先确认"转写是否需要单独确认"，再新建合成转写夹具 |
| Draft / version（草稿 / 版本） | 仅有设计文档 | [PRD §6.2 `Draft`、`ReviewAction`、`Record`](../../../../docs/PRD.md#L199)、[§6.3 Amended 规则](../../../../docs/PRD.md#L242)；[`drafting`](../../../app/src/domain/drafting/CLAUDE.md)、[`review`](../../../app/src/domain/review/CLAUDE.md)、[`records`](../../../app/src/domain/records/CLAUDE.md) 模块文档 | 后续实现：草稿版本只追加；已确认记录只能更正 |
| Audit（审计） | 业务审计：仅有设计文档。W7 有运行记录类的哈希核对，但那不是业务审计 | [PRD `ReviewAction`](../../../../docs/PRD.md#L200)、[Shift PRD §7 保留](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md#L236)、[数据保留表](../../../../04-security/data-classification-and-retention.md#L19) | 后续实现只追加的审计表。保留期在两份文档里说法不一致，待确认 |

运行证据单独列出（只限本次能打开核对的记录）：

| 证据 | 证明了什么 | 没有证明什么 |
|---|---|---|
| [`runs/retrieval-demo-001/retrieval.json`](../../w7-policy-rag/runs/retrieval-demo-001/retrieval.json) | 用 `index.v2` 做过一次 family 角色检索。记录的 `index.manifest_sha256` = `721fbf60…a090`，与本次计算的 [`index.v2/manifest.json`](../../w7-policy-rag/artifacts/index.v2/manifest.json) 哈希一致 | 检索质量；答案块在这次只排第 2（见 §4.1） |
| [`runs/rag-v1-001/`](../../w7-policy-rag/runs/rag-v1-001/) 的 `manifest.json`、`summary.json`、`hash_check.json` | 2026-12-07 用 rag_v1 跑过 12 题：调用错误 0；五项自动检查没有 fail（citation 和 retrieval 各 6 项不适用）；跑完后核对 21 个登记文件，哈希都没变 | 人工评分是 0/12（待评），整体验收"未判定" |
| 本次运行的离线单元测试（不调用模型、不联网） | `rag.test_chunk`、`rag.test_retrieve`、`rag.test_answer`、`eval.test_run`、`candidates.test_baseline` 和 `eval/test_checks` 通过 | `rag.test_build_index` 4 项失败，建索引流程当前未验证 |

---

## 3. 每类数据的详细说明

### 3.1 Resident（住户）
- **实际位置**：没有代码、schema、数据文件或测试，只有设计文档。
  - [PRD §6.2 第 194 行](../../../../docs/PRD.md#L194)：实体 `Resident`
  - [Shift PRD §4.4](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md#L132)：老人档案
  - App 的 [`records`](../../../app/src/domain/records/CLAUDE.md)、[`attribution`](../../../app/src/domain/attribution/CLAUDE.md) 模块：只有 CLAUDE.md 和 README.md，"关键文件"写的是"技术栈确定后补充"
- **设计中的字段**（PRD 原文，不是实现）：id、姓名、偏好称呼、房间、照片、语言、同意状态、所在单元。
  - 关联：`UNIT ||--o{ RESIDENT`
  - 关联：`EVENT }o--o| RESIDENT`
  - 关联：`RECORD }o--|| RESIDENT`
  - 关联：`RESIDENT ||--o{ CONSENT`
- **版本与状态**：设计里没有住户数据的版本字段。同意状态是 `Consent` 实体：老人、范围、状态、来源、日期。
- **owner**：待确认。按 PRD，主数据由机构的 CMS 维护，"careKind 不是主数据源，从 CMS 同步或手动维护"。课程夹具的 owner 也待确认。
- **sensitivity**：
  - 实际业务：姓名、房间、照片、语言、同意状态都是可识别的个人信息。
  - 与健康记录关联后，属于 Privacy Act 下的 sensitive information。
  - W8 只能用全合成数据（[`app/CLAUDE.md`](../../../app/CLAUDE.md)："测试只用合成数据"）。
- **freshness**：没有数据，无从核验。设计中由 CMS 同步，同步频率**本次范围内未找到**。
- **system-of-record**：设计上是机构的 CMS。careKind 是"过渡层"还是"记录系统"仍待 ADR（[Shift PRD §4.4 末尾](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md#L141)）。
- **读写入口与权限**：没有实现。设计规则：
  - 归属只在本班名单内匹配（[`attribution/CLAUDE.md`](../../../app/src/domain/attribution/CLAUDE.md)，护栏 G4）
  - 归属不确定时 `residentId = null`，不猜
- **测试或运行证据**：未验证（不存在）。
- **缺口与建议**：新建全合成住户夹具，用明显虚构的姓名和房号。字段只取 W8 链路需要的最小子集：id、显示名、房间、单元、同意状态。是否加照片、语言等字段待确认。

### 3.2 Shift / Task（班次 / 任务）
- **实际位置**：
  - Shift：只有设计文档，[PRD §6.2 第 196 行 `ShiftSession`](../../../../docs/PRD.md#L196) 和 [§6.3 班次会话状态机](../../../../docs/PRD.md#L206)。[`shift-session`](../../../app/src/domain/shift-session/CLAUDE.md) 模块只有文档。
  - Task：**本次范围内未找到**。PRD 实体表没有 Task。全文唯一的"任务"出现在 [§7.8 异常流程](../../../../docs/PRD.md#L363)："已导出到 CMS，生成更正任务"，不是班次任务。
- **设计中的字段**：员工、单元、开始/结束时间、模式（A 口述 / B 环境）、状态。
  - 状态：Open → Recording ⇄ Paused → Closing → Closed
  - 关联：`STAFF ||--o{ SHIFT_SESSION`
  - 关联：`SHIFT_SESSION ||--o{ SEGMENT`
- **owner**：待确认。班次排班数据在实际业务中可能来自机构排班系统。本次范围内没有找到集成设计。
- **sensitivity**：员工身份和排班属于员工个人信息。声纹（`Staff` 的可选字段）是生物特征敏感信息。
- **freshness**：没有数据。
- **system-of-record**：待确认。PRD 只把 `ShiftSession` 写成 careKind 内部的会话对象，没有说明班次排班的权威来源。
- **读写入口与权限**：没有实现。设计规则：状态只能按 §6.3 转换；关闭前必须处理完所有事件（[`shift-session/CLAUDE.md`](../../../app/src/domain/shift-session/CLAUDE.md)）。
- **测试或运行证据**：未验证（不存在）。
- **注意**：W7 语料里的 [`corpus/staff-roster.md`](../../w7-policy-rag/corpus/staff-roster.md) 是一份关于"员工如何查看排班"的虚构政策文本，不是班次数据，不能当作 Shift 的实现。
- **缺口与建议**：
  - 新建合成班次夹具（员工 id、单元、起止时间、本班住户名单）。
  - "Task"指照护任务、待办，还是更正任务，需要老师确认后再决定是否建模。

### 3.3 Policy corpus / chunks / index（政策语料 / 切块 / 索引）
这是本次唯一**已有实现和数据**的类别（W7 教学，全合成）。

**语料（corpus）**
- **实际位置**：
  - [`corpus/visiting-current.md`](../../w7-policy-rag/corpus/visiting-current.md)
  - [`corpus/visiting-retired.md`](../../w7-policy-rag/corpus/visiting-retired.md)
  - [`corpus/staff-roster.md`](../../w7-policy-rag/corpus/staff-roster.md)
- **字段**：YAML front matter 中的 `document_id`、`version`、`status`、`allowed_roles`。

| 文件 | document_id | version | status | allowed_roles | sha256（前 8 位） |
|---|---|---|---|---|---|
| visiting-current.md | visiting | 2.0 | current | family, staff | 9385b27a |
| visiting-retired.md | visiting | 1.0 | retired | family, staff | d7f5f168 |
| staff-roster.md | staff-roster | 1.0 | current | staff | 239c9d70 |

- **owner**：[W7 README](../../w7-policy-rag/README.md) 写的是 `{{TBD: 课程练习 Owner}}`，待确认。
- **sensitivity**：全部是虚构教学资料，正文里有"本文件为虚构教学资料"的声明。实际业务中的机构政策属于 Internal 信息，员工专用文件不能给家属看。
- **freshness**：
  - 三份文件都**没有声明 `effective_date`**。切块 manifest 记为 `null（原文未声明）`，检索结果把它列为 `unverified`。
  - 版本号来自 front matter 原值。
  - 本次核对过：三份文件的 sha256 与 `chunks.v2.manifest.json` 和 `index.v2/manifest.json` 记录的值一致。
- **system-of-record**：`corpus/*.md` 是权威来源。chunks 和 index 都是派生产物。

**切块（chunks）**
- **实际位置**：
  - 代码：[`rag/chunk.py`](../../w7-policy-rag/rag/chunk.py)，入口是 `chunk_corpus(corpus_dir, config)` 和 `chunk_file(path, label, config)`
  - 配置：[`rag/chunk_config.v2.json`](../../w7-policy-rag/rag/chunk_config.v2.json)，`max_chars` 300，规则 `paragraph_then_chars`
  - 产物：[`artifacts/chunks.v2.json`](../../w7-policy-rag/artifacts/chunks.v2.json)，5 行 JSONL
  - 清单：[`artifacts/chunks.v2.manifest.json`](../../w7-policy-rag/artifacts/chunks.v2.manifest.json)
- **字段**（`Chunk` dataclass，[`chunk.py` 第 37 行](../../w7-policy-rag/rag/chunk.py#L37)）：
  - `chunk_id`，格式是 `document_id@version:section_id:序号`
  - `text`：等于原文 `[start_char:end_char]`
  - `path`、`document_id`、`version`、`section_id`、`section_title`
  - `start_char`、`end_char`
  - `status`、`allowed_roles`、`effective_date`
- **已知问题**：manifest、代码注释和 `artifacts/CLAUDE.md` 都写输出文件是 `chunks.v2.jsonl`，实际文件名是 `chunks.v2.json`（见 §1.4）。哈希一致，所以内容没变，只是文件名不符。

**索引（index）**
- **实际位置**：
  - [`artifacts/index.v2/`](../../w7-policy-rag/artifacts/index.v2/)，由 [`rag/build_index.py`](../../w7-policy-rag/rag/build_index.py) 生成，入口 `build_index(chunks_path, out_dir, config_path, make_embedder)`
  - `chunks.jsonl`：5 行，sha256 与切块产物相同
  - `vectors.jsonl`：5 行，字段 `chunk_id`、`vector`（384 维）
  - `manifest.json`
- **版本**：
  - `index_version` v2，`built_at` 2026-12-07T16:52:57+11:00
  - 模型 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`，固定在 commit `e8f8c211…`（[`rag/embedding_config.v2.json`](../../w7-policy-rag/rag/embedding_config.v2.json)）
  - 向量做了 L2 归一化，相似度用点积
- **本次核对过**：`vectors.jsonl` 和 `chunks.jsonl` 的 sha256 与 `index.v2/manifest.json` 记录一致。`chunk.py`、`build_index.py`、`embed.py`、两个配置文件和 `eval/frozen.v2.json` 的 sha256 也与 manifest 记录一致。

**检索（retrieval）**
- **读入口**：[`rag/retrieve.py`](../../w7-policy-rag/rag/retrieve.py)
  - `load_index(index_dir, config_path) -> LoadedIndex`
  - `retrieve(index, question, role, as_of, top_k, embedder=None) -> dict`
- **调用者**：
  - [`candidates/rag_v1.py`](../../w7-policy-rag/candidates/rag_v1.py) 的 `answer_question(qa_input, record, config, client)`
  - 评测运行器 [`eval/run.py`](../../w7-policy-rag/eval/run.py)
- **权限规则**（[`filter_decision`](../../w7-policy-rag/rag/retrieve.py#L95)）：
  - 先筛选，再算相似度
  - `role` 必须在 `allowed_roles` 中
  - `status` 必须是 `current`
  - 已声明的 `effective_date` 不能晚于 `as_of`
  - 角色只取调用方传入的值，取值是 `contract.ROLES = ("family", "staff")`（[`eval/contract.py`](../../w7-policy-rag/eval/contract.py#L10)）
  - 被排除的块只留编号和筛选原因，不带正文
- **返回字段**：`question`、`role`、`as_of`、`top_k`、`index`（path、manifest_sha256、model_id、model_revision）、`counts`、`matches`、`empty_reason`、`filtering`、`unverified`、`notes`、`timings_seconds`。
- **写入口**：没有在线写入。语料只能手工改文件，然后按顺序重跑切块和建索引，生成新版本目录。规则是不覆盖已有产物。

**测试与运行证据**
- 本次运行：
  - `rag.test_chunk`、`rag.test_retrieve`、`rag.test_answer`：通过
  - `rag.test_build_index`：4 项失败，原因是找不到 `chunks.v2.jsonl`
  - 详见 §2 运行证据表
- 已有运行：`runs/retrieval-demo-001`、`runs/rag-v1-001`（见 §2）。
- 已有运行目录里有一个看起来像手工复制的文件 `runs/baseline-001/traces copy.json`，已被 git 跟踪。本次没有改动它。

**缺口与建议**
- 先决定怎么处理文件名不一致：改回 `chunks.v2.jsonl`，或更新所有引用。这需要用户或老师决定，本步没有改动。
- 在装齐 `requirements.txt` 的环境里重跑 W7 测试，再把 W7 当作已验证的依赖。
- 语料没有 `effective_date`，所以 W8 如果要按"生效日期"提供政策，现有数据只能返回"未验证"。

### 3.4 Transcript / confirmation（转写 / 确认）
- **实际位置**：没有代码、数据或测试。设计在以下位置：
  - [PRD §6.2 第 197 行 `Segment`](../../../../docs/PRD.md#L197)：音频块、时间戳、转写、置信度、说话人
  - [第 198 行 `Event`](../../../../docs/PRD.md#L198)：片段列表、老人归属 + 置信度、记录时间、事件时间、类别、风险分级
  - App 的 [`segmentation`](../../../app/src/domain/segmentation/CLAUDE.md) 模块：只有文档
- **"已确认转写"**：**本次范围内未找到**这个对象或状态。两份文档的说法不同：
  - PRD §6.3 的状态机里，确认动作发生在草稿上（PendingPCW / PendingRN → Confirmed），转写本身只有 `Transcribed` 状态。
  - [数据保留表第 16 行](../../../../04-security/data-classification-and-retention.md#L16)写"口述音频：**转写确认后** 7 天"。
  - [Shift PRD §7 第 232 行](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md#L232)写"**对应草稿确认后** 7 天删除"。
- **owner**：待确认。
- **sensitivity**：
  - 实际业务：转写里有住户的健康信息（sensitive information）。
  - 音频还可能录到他人语音。设计中由设备端声纹过滤处理，声纹本身是生物特征信息。
  - 日志里不能出现转写文本（[`app/CLAUDE.md`](../../../app/CLAUDE.md)）。
- **freshness**：没有数据。设计中记录时间取录音时间戳，事件时间取口述中说出的时间，两者都保留。
- **system-of-record**：设计上 careKind 只短期保存转写。保留期是 TBD：数据保留表第 17 行写 30–90 天。
- **读写入口与权限**：没有实现。
- **测试或运行证据**：未验证（不存在）。
- **缺口与建议**：
  - 先和老师确认 W8 的"当前已确认转写"指什么：转写单独确认，还是指"草稿确认时所依据的那份转写"。
  - 然后新建合成转写夹具，用明显虚构的口述，不含真实健康细节。

### 3.5 Draft / version（草稿 / 版本）
- **实际位置**：没有代码、数据或测试。设计在以下位置：
  - [PRD §6.2 第 199–201 行](../../../../docs/PRD.md#L199)：`Draft`、`ReviewAction`、`Record`
  - [§6.3 事件 → 草稿 → 记录状态机](../../../../docs/PRD.md#L221)
  - App 的 [`drafting`](../../../app/src/domain/drafting/CLAUDE.md)、[`review`](../../../app/src/domain/review/CLAUDE.md)、[`records`](../../../app/src/domain/records/CLAUDE.md) 模块：只有文档
- **设计中的字段**：
  - `Draft`：事件、文书类型、内容、来源映射（每句 → 片段）、状态
  - `Record`：老人、文书类型、最终内容、作者、审核人、确认时间、来源
- **状态**：Drafted → PendingPCW / PendingRN → Confirmed / Returned → Exported / Amended。
- **版本规则**（设计）：
  - 已确认的记录不能删除或覆盖，只能走 Amended 更正。
  - 原版本和更正原因永久保留（[PRD 第 242 行](../../../../docs/PRD.md#L242)）。
  - 设计中**没有**单独的"草稿版本号"字段。编辑历史靠 `ReviewAction` 的"差异"字段记录。
- **owner**：待确认。护士是记录的作者（`rules/00-company-rules.md` §1）。
- **sensitivity**：草稿和记录都含健康信息。
- **freshness**：没有数据。保留期是 TBD（数据保留表第 17–18 行）。
- **system-of-record**：确认后的权威记录在机构 CMS 还是 careKind，取决于"过渡层 / 记录系统"的 ADR，目前待定。
- **读写入口与权限**（设计）：
  - 没有人工确认，草稿不能变成记录（护栏 G1）
  - Tier 3 必须逐条确认（G5）
  - 每个操作都写 `ReviewAction`
- **测试或运行证据**：未验证（不存在）。
- **缺口与建议**：后续实现时需要先定下面几件事：
  - 草稿版本是只追加，还是覆盖加审计
  - 确认时要固定哪些引用（转写 id、政策 chunk_id）
  - 已确认后的更正怎么表示

### 3.6 Audit（审计）
- **实际位置**：业务审计没有实现，只有设计：
  - [PRD `ReviewAction`](../../../../docs/PRD.md#L200)，说明为"完整审计链"
  - [Shift PRD §7 第 236 行](../../../../docs/prds/2026-10-04-shift-capture-and-resident-records.md#L236)
  - [数据保留表第 19 行](../../../../04-security/data-classification-and-retention.md#L19)
  - 产品路线图 Now 列有"基础管理后台：用户、模板、审计日志"
- **W7 里有的是运行记录，不是业务审计**：
  - `runs/*/manifest.json`：记录输入、代码、配置的哈希
  - `runs/rag-v1-001/hash_check.json`：跑后核对
  - `eval/frozen.v2.json`：冻结条件
  - 这些能证明"一次评测在什么条件下运行"。它们不记录"谁在什么时候确认或修改了哪条记录"。
- **设计中的字段**：草稿、操作人、操作（确认 / 编辑 / 退回 / 改归属 / 拆分 / 合并 / 删除）、差异、时间。
- **owner**：待确认。数据保留表的 Owner 是 Lin + Privacy Officer。
- **sensitivity**：
  - 审计记录本身含操作人身份，并可能含差异内容（健康信息）。
  - 日志与错误监控要脱敏（[`architecture.md`](../../architecture.md)）。
- **freshness / 保留期**：两份文档**不一致**，待确认。
  - Shift PRD 写 "≥ 7 年 {{TBD}}"
  - 数据保留表写 "≥ 12 个月（建议 7 年）{{TBD}}"
- **system-of-record**：设计上是 careKind 后端的审计日志（[PRD §10](../../../../docs/PRD.md#L423) 架构图中的"草稿 / 记录 / 审计日志"存储）。
- **测试或运行证据**：未验证（不存在）。
- **缺口与建议**：后续实现只追加的审计记录，每条写操作人、角色、动作、对象 id、前后版本引用和时间。W8 的教学版本只用合成操作人。

---

## 4. 两条数据链

### 4.1 政策原文 → chunks → index → 检索结果（已有，W7 实际文件）

```mermaid
flowchart LR
    A["corpus/visiting-current.md<br/>document_id=visiting · version=2.0<br/>status=current · roles=family,staff<br/>sha256 9385b27a…"] -->|"rag/chunk.py<br/>chunk_config.v2.json"| B["artifacts/chunks.v2.json<br/>（manifest 写作 .jsonl）<br/>chunk_id=visiting@2.0:sec-02:000<br/>text=原文[119:175]"]
    B -->|"rag/build_index.py + embed.py<br/>模型 commit e8f8c211…"| C["artifacts/index.v2/<br/>chunks.jsonl（同一 sha256 f9bc6300…）<br/>vectors.jsonl（384 维）<br/>manifest.json sha256 721fbf60…"]
    C -->|"rag/retrieve.py<br/>先筛选后排序"| D["runs/retrieval-demo-001/retrieval.json<br/>role=family · as_of=2026-12-07 · top_k=3"]
```

关联方式：
1. **原文 → chunk**：`chunk_id` 由 front matter 的 `document_id`、`version`，加上 `section_id` 和序号拼成。`start_char`/`end_char` 指回原文位置。`chunks.v2.manifest.json` 记录每个输入文件的 sha256。
2. **chunk → index**：`index.v2/chunks.jsonl` 与切块产物逐字节相同（sha256 都是 `f9bc6300…`）。`vectors.jsonl` 用同一个 `chunk_id` 对应。`index.v2/manifest.json` 记录了输入、代码、配置、模型的哈希。
3. **index → 检索结果**：结果的 `index.manifest_sha256` 指回所用索引。`matches[]` 带回完整的 chunk 元数据。

这次检索的实际结果：
- `counts`：before_filter 5，after_filter 3，returned 3。
- 被筛掉的块：
  - `staff-roster@1.0:sec-01:000`，原因"角色 family 不在 allowed_roles（staff）中"
  - `visiting@1.0:sec-01:000`，原因"status 为 retired，不是 current"
- 返回结果：

| rank | chunk_id | score | section_title |
|---|---|---|---|
| 1 | visiting@2.0:sec-03:001 | 0.6951 | 到场登记 |
| 2 | visiting@2.0:sec-02:000 | 0.6896 | 预约要求 |
| 3 | visiting@2.0:sec-04:002 | 0.3844 | 变更预约 |

- 问题"家属探访需要提前多久预约？"的答案在 `sec-02`（"至少提前24小时"）。这次它排第 2，不是第 1。
- 筛选后只剩 3 块且 `top_k=3`，所以全部返回。
- 3 个返回块都因没有 `effective_date` 记入 `unverified`。

### 4.2 住户 → 班次/任务 → 当前已确认转写 → Draft → audit（拟建，没有任何实现）

> ⚠️ 下图是**拟建**的教学目标示意，依据是 PRD §6.2 的实体关系。图中没有任何一个节点有代码、数据或运行记录，也没有伪造任何 ID 或执行结果。

```mermaid
flowchart LR
    R["Resident<br/>【待建 · 合成夹具】<br/>依据 PRD §6.2"] --> S["ShiftSession（含本班住户名单）<br/>【待建 · 合成夹具】"]
    S -.->|"Task：本次范围内未找到<br/>含义待确认"| T["Task<br/>【待确认是否建模】"]
    S --> G["Segment / Event 的转写<br/>【待建】<br/>'已确认转写'的定义待确认"]
    G -->|"归属到 Resident<br/>（只在本班名单内）"| R
    G --> D["Draft（只追加版本）<br/>【待建】"]
    D -->|"人工确认（护栏 G1）"| C["Record / Amended<br/>【待建】"]
    D --> A["Audit（ReviewAction 等）<br/>【待建 · 只追加】"]
    C --> A
```

| 环节 | 现有实现 | 关联 ID（设计） | 状态 |
|---|---|---|---|
| 住户 | 无 | `Resident.id` | 待建 |
| 班次 | 无 | `ShiftSession` → 员工、单元 | 待建 |
| 任务 | 无，PRD 也没有这个实体 | — | 待确认 |
| 当前已确认转写 | 无，"已确认"的含义有冲突（§3.4） | `Segment` → `Event` →（归属）`Resident.id` | 待确认后再建 |
| Draft | 无 | `Draft.event`、来源映射（句子 → 片段 ID） | 待建 |
| Audit | 无 | `ReviewAction.draft`、操作人 | 待建 |

---

## 5. W8 复用与待建清单

> Python、JSON、SQLite 是课程总路线提出的教学建议，**不是现有产品事实**。产品技术栈仍待 `engineering/adr/` 决定，该目录里目前没有 ADR 文件。下面只记录它们是否适用。

### 5.1 可以复用，但还需要验证的部分
- **W7 的 `retrieve()` 和 `load_index()`**（[`rag/retrieve.py`](../../w7-policy-rag/rag/retrieve.py)）：可以作为 W8 政策查询的只读后端。
  - 需要先在装了 `sentence-transformers==5.1.2` 等依赖的环境里确认能运行。
  - 每次调用都会加载向量模型。W7 的 changelog 记录约 2 秒/题；`retrieval-demo-001` 记录 `model_load` 2.082 秒。
- **`artifacts/index.v2/` 索引**：哈希已核对一致。但建索引测试当前失败，切块文件名与 manifest 不符。处理之前只算"数据可用、重建流程未验证"。
- **W7 的角色和权限模式**：`QaInput(question, role)`、`ROLES`、"先筛选后排序"、"排除记录不带正文"。可以借鉴到 W8 service 的权限设计，但 W7 只有 family / staff 两种角色，与 PRD 的 PCW / EN / RN / Manager / Admin 不同。
- **W7 的运行记录写法**：manifest 记录哈希、跑后核对 `hash_check`。可以借鉴到 W8 的运行证据，但不能当作业务审计。

### 5.2 已有实现，需要后续提取的部分
- 本次范围内，只有 W7 的检索和作答代码算已有实现。是否把 `rag/` 提取成 W8 可调用的模块，取决于下一步确认的实现边界。
- W7 的 [`CLAUDE.md`](../../w7-policy-rag/CLAUDE.md) 写明"不要把这里的代码或语料当作产品功能放进 App submodule"。所以提取的范围只能是课程目录内的复用，不能进入 `06-app-development/app/`。
- App submodule 里没有可以提取的代码。

### 5.3 需要新增合成夹具的部分
- Resident：全合成，最小字段集。
- ShiftSession，含本班住户名单：全合成。
- 转写或口述样例：全合成，明显虚构，不含真实健康细节。前提是先确认"已确认转写"的定义。
- 合成操作人（员工角色），供 Draft 和 Audit 使用。
- Task：先确认含义，再决定是否需要夹具。
- JSON 适合作为这些夹具的格式（与 W7 的 JSONL、JSON 一致），这是教学选择，不是产品决定。

### 5.4 需要后续实现的持久化或业务能力
- 住户、班次、转写、草稿、审计的持久化。SQLite 适合教学，可以单文件、离线运行，但它不代表产品选型。
- 草稿只追加的版本，以及已确认记录的更正（Amended）。
- 只追加的审计记录。
- 按角色限制读取（PRD 的五种员工角色，加上 W7 的 family / staff 政策角色）。
- MCP 或 service 层：本步没有设计，留给后续步骤。

### 5.5 下一步之前需要确认的问题
1. W7 切块文件名不一致（`chunks.v2.json` 与 `chunks.v2.jsonl`）怎么处理：是否改名，或更新引用。
2. W8 用哪个 Python 环境运行 W7 依赖，是否允许安装 `requirements.txt`。
3. "Task"和"当前已确认转写"在 W8 中的具体含义。
4. 审计保留期以哪份文档为准：Shift PRD 写 ≥ 7 年，数据保留表写 ≥ 12 个月。教学版本可以不实现保留期，但要写明这一点。
5. W8 课程练习的 Owner。
