# W8 第 03 步：合成数据和关联校验

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 12/12/2026

> 读者：老师和学员。本文件说明第 03 步建了哪些合成数据、它们怎么互相关联，以及数据校验能证明什么、不能证明什么。
> 前两步：[data-inventory.md](data-inventory.md)（盘点）、[scope-and-decisions.md](scope-and-decisions.md)（教学定义和边界）。
> 阅读版网页：[3 fixtures-guide.html](3%20fixtures-guide.html)（展示用，以本文件和 JSON 为准）。

**全部数据都是虚构的。** 机构、员工、家属、住户和转录都写"示例"，不对应真实的人或机构，不含真实健康资料。数据集版本 `1.0.0`，维护人 Alex。

## 1. 本步的文件

| 文件 | 用途 | 记录数 |
|---|---|---|
| [`fixtures/organisations.json`](../fixtures/organisations.json) | 机构：示例机构 A、示例机构 B | 2 |
| [`fixtures/principals.json`](../fixtures/principals.json) | 操作人：3 名员工（staff）和 1 名家属（family），各自的所属机构和分配范围 | 4 |
| [`fixtures/residents.json`](../fixtures/residents.json) | 住户：显示名、房间、日常喜好 | 4 |
| [`fixtures/shifts.json`](../fixtures/shifts.json) | 班次：起止时间，以及每名员工在这个班次分配到哪些住户 | 2 |
| [`fixtures/tasks.json`](../fixtures/tasks.json) | 照护任务：每条关联一个班次、一位住户、一名被分配的员工 | 4 |
| [`fixtures/transcripts.json`](../fixtures/transcripts.json) | 转录：各版本的文字，以及针对具体版本的人工确认 | 3 |
| [`fixtures/manifest.json`](../fixtures/manifest.json) | 文件清单、数据集版本、维护人、`synthetic: true`、固定示例时间、各文件记录数 | — |
| [`src/carekind_w8/cli/validate_fixtures.py`](../src/carekind_w8/cli/validate_fixtures.py) | 只读的数据校验命令 | — |
| [`tests/test_validate_fixtures.py`](../tests/test_validate_fixtures.py) | 校验器的正例和负例测试（unittest） | 15 项 |

固定示例时间（`example_now`）是 `2026-12-11T16:00:00+11:00`。所有转录和确认时间都在它之前，后续步骤可以用它代替"现在"，让结果每次都一样。

## 2. 两个机构里有什么

| | 示例机构 A（`ORG-A`） | 示例机构 B（`ORG-B`） |
|---|---|---|
| 员工 | `STAFF-A1` 示例员工 A1、`STAFF-A2` 示例员工 A2 | `STAFF-B1` 示例员工 B1 |
| 家属 | `FAMILY-A01` 示例家属 A01（关联住户 `RES-A01`） | — |
| 住户 | `RES-A01`、`RES-A02`、`RES-A03` | `RES-B01` |
| 班次 | `SHIFT-A-AM` 早班，2026-12-11 07:00–15:00 | `SHIFT-B-AM` 早班，2026-12-11 07:00–15:00 |
| 任务 | `TASK-A01` 协助早餐、`TASK-A02` 陪同花园散步、`TASK-A03` 协助挑选当天衣物 | `TASK-B01` 陪同参加合唱活动 |

班次 `SHIFT-A-AM` 的分配：

| 员工 | 分配到的住户 | 任务 |
|---|---|---|
| `STAFF-A1` | `RES-A01`、`RES-A02` | `TASK-A01`、`TASK-A02` |
| `STAFF-A2` | `RES-A03` | `TASK-A03` |

**在同一机构 ≠ 已分配给这名员工。** `RES-A03` 和 `STAFF-A1` 都在机构 A，但这个班次里 `RES-A03` 只分配给了 `STAFF-A2`。所以"同一机构"不能当作读取住户或任务的理由；后续权限要看班次里的实际分配。

分配范围在两个文件里各写了一次：`principals.json` 的 `assigned_shift_ids` 写员工参加哪些班次，`shifts.json` 的 `assignments` 写这名员工在班次里负责哪些住户。校验器要求两边一致。

家属 `FAMILY-A01` 只有 `related_resident_ids`，没有班次分配。按第 02 步的教学角色，family 只能搜索允许 family 阅读的政策。

## 3. 一条完整的数据链

以员工 A1 的早餐任务为例，每一步都能在 JSON 里查到：

| 环节 | ID | 内容 | 在哪个文件 |
|---|---|---|---|
| 员工 | `STAFF-A1` | 示例员工 A1，staff，属于 `ORG-A` | principals.json |
| 班次 | `SHIFT-A-AM` | 示例机构 A 早班；A1 分配到 `RES-A01`、`RES-A02` | shifts.json |
| 住户 | `RES-A01` | 示例住户 A01，房间 A-101 | residents.json |
| 任务 | `TASK-A01` | 协助早餐（班次 `SHIFT-A-AM`，员工 `STAFF-A1`，住户 `RES-A01`） | tasks.json |
| 转录 | `TR-A01` | 当前版本 v1："示例住户 A01 早餐吃了吐司，喝了一杯温水，说九点半想去活动室听音乐。" | transcripts.json |
| 确认 | `TR-A01` v1 | `STAFF-A1` 在 2026-12-11 08:45（+11:00）确认 v1 | transcripts.json |

校验器检查的正是这些连接：任务的员工、住户、班次都在同一机构；员工在这个班次确实被分配了这位住户；转录的 `resident_id`、`organisation_id` 与任务一致。

## 4. 三种转录状态

转录没有单独的"状态"字段。状态由两件事决定：`current_version` 是哪个版本，`confirmations` 里有没有**针对这个版本**的确认。

| 转录 | 任务 | 版本 | 确认记录 | 状态 |
|---|---|---|---|---|
| `TR-A01` | `TASK-A01` | v1（当前） | v1：`STAFF-A1`，08:45 | **当前版本已确认** |
| `TR-A02` | `TASK-A02` | v1（当前） | 没有 | **当前版本未确认** |
| `TR-A03` | `TASK-A03` | v1："协助示例住户 A03 挑选了蓝色外套。" → v2（当前）："协助示例住户 A03 挑选了蓝色外套和灰色围巾。" | v1：`STAFF-A2`，09:35；v2：没有 | **修改后待重新确认** |

怎么区别：
- 确认记录写明是**哪一个版本**（`version`）、谁确认的（`confirmed_by`）、什么时候（`confirmed_at`）。未确认的版本就是没有对应的确认记录，不会出现空的确认人或时间。
- `TR-A03` 在 11:05 编辑出 v2。v1 和它在 09:35 的确认都保留着，但这条确认**只属于 v1**，不能套用到 v2。v2 要由人重新确认。
- "未确认"和"修改后待重新确认"都是**合法的教学数据**，校验器不会把它们当成坏数据。

转录确认只表示"有人检查过这个版本的文字"。它**不表示**任务已经完成（任务没有完成状态字段，确认也不会改动任务），**也不表示** Draft 审核通过（本步没有 Draft，Draft 审核本课不实现，见 [scope-and-decisions.md §3.3](scope-and-decisions.md)）。

本步**没有**创建 Draft、正式记录、审计记录或数据库，也没有把这些数据加入 W7 政策索引。

## 5. 数据校验

运行方法见 [W8 README](../README.md) 的"校验合成数据"。命令是只读的，不会修改或修复任何文件。

| 检查项 | 例子 |
|---|---|
| JSON 能读取，必要字段和类型正确 | `current_version` 必须是整数；时间必须带时区 |
| 各实体 ID 唯一 | 两条 `RES-A01` 会报错 |
| 引用的机构、员工、住户、班次、任务存在 | 任务指向不存在的 `RES-A99` 会报错 |
| 机构和分配关系一致 | 任务的住户属于别的机构，或员工在这个班次没被分配这位住户，会报错 |
| 转录与任务一致 | 转录的 `resident_id` 和任务不同会报错 |
| 版本号与 current_version | 版本号重复、`current_version` 不存在或不是最新版本会报错 |
| 确认记录 | 指向不存在的版本、确认人不存在或不属于该机构、确认时间早于版本创建时间会报错 |
| manifest | 漏列文件、记录数不对、`synthetic` 不是 true 会报错 |

错误信息的格式是"文件 · 记录 ID · 字段：原因"，例如：
```
❌ tasks.json · TASK-A01 · resident_id：引用的住户 RES-A99 不存在（residents.json 中没有）
```
数据合法退出码 0；有错误退出码 1；找不到目录退出码 2。

**12/12/2026 实际运行结果**：
- 正式数据：8 项检查全部通过，0 个错误，退出码 0；三条转录分别识别为"当前版本已确认 / 当前版本未确认 / 修改后待重新确认"。
- 测试：`unittest` 15 项全部通过。其中 6 个负例是本步要求的（重复 ID、引用不存在的住户、任务和住户机构不一致、转录 `resident_id` 与任务不一致、`current_version` 不存在、确认指向不存在的版本），另有"员工未被分配却挂了任务"、JSON 损坏、CLI 退出码等测试。负例都在临时目录里改坏副本，正式 `fixtures/` 没有变化（测试核对了文件哈希）。

### 校验通过代表什么
- JSON 结构符合本步的最小数据约定。
- 所有 ID 唯一，引用都能找到，机构和分配关系前后一致。
- 每条转录的版本和确认记录在数据上说得通。

### 校验通过不代表什么（尚未验证）
- **权限功能**：没有任何代码根据这些数据允许或拒绝访问。
- 读取住户、读取任务、搜索政策、创建 Draft 的 service 和 MCP 工具：都还没写。
- 完整的 domain 契约、repository、数据库：都还没做。本步只是最小数据约定。

## 6. 后续业务测试场景（业务逻辑尚未实现）

下面是以后实现权限和 Draft 时要写的测试，**现在只是预期**，没有代码执行过它们。

| # | 场景 | 用到的数据 | 预期 |
|---|---|---|---|
| 1 | 已分配 | `STAFF-A1` 读取 `RES-A01` / `TASK-A01` | 允许 |
| 2 | 同机构但未分配 | `STAFF-A1` 读取 `RES-A03` / `TASK-A03` | 拒绝 |
| 3 | 跨机构 | `STAFF-A1` 读取 `RES-B01` / `TASK-B01`；`STAFF-B1` 读取 `RES-A01` | 拒绝 |
| 4 | family | `FAMILY-A01` 读取关联住户 `RES-A01` 或任务 `TASK-A01` | 拒绝（family 只能搜索允许 family 阅读的政策） |
| 5 | 当前已确认 | `STAFF-A1` 用 `TR-A01`（v1 已确认）创建 Draft | 允许，Draft 状态为"待审核" |
| 6 | 未确认 | `STAFF-A1` 用 `TR-A02`（v1 未确认）创建 Draft | 拒绝 |
| 7 | 编辑后待重新确认 | `STAFF-A2` 用 `TR-A03`（当前 v2 未确认）创建 Draft | 拒绝；也不能改用旧的 v1，因为 v1 不是当前版本 |

## 7. 修改数据时
- 改完任何 JSON 都要重新运行校验，退出码必须是 0。
- 增删记录时同步 `manifest.json` 的 `record_count`。
- 修改转录文字要新增版本，保留旧版本和旧确认。
- 网页 [3 fixtures-guide.html](3%20fixtures-guide.html) 内嵌了一份数据副本，不会自动同步；JSON 改了要同步网页和本文件。

## 8. 下一步
第 04 步定义四个业务功能的输入、输出和错误规则：[contracts.md](contracts.md)（阅读版 [4 contracts.html](4%20contracts.html)）。repository、service 和权限判断在更后面的步骤实现。本步没有提前实现。
