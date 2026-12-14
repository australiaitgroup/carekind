# W8 第 04 步：统一的数据格式和错误规则（调用约定）

Owner: Alex（课程维护人，不是产品数据 owner） · Status: Draft · Last reviewed: 13/12/2026

> 读者：老师和学员。本文件约定四个业务功能"接收什么、返回什么、失败时怎么说"。
> 前几步：[data-inventory.md](data-inventory.md)（盘点）、[scope-and-decisions.md](scope-and-decisions.md)（教学定义和边界）、[fixtures-guide.md](fixtures-guide.md)（合成数据）。
> 阅读版网页：[4 contracts.html](4%20contracts.html)（展示用，以本文件和 Python 定义为准）。
> Python 定义：[`src/carekind_w8/domain/models.py`](../src/carekind_w8/domain/models.py)、[`errors.py`](../src/carekind_w8/domain/errors.py)。

**本步只定义调用约定，业务功能尚未实现。** 没有 repository、没有业务 service、没有权限判断、没有 MCP server、没有数据库，也没有保存过任何 Draft。真正执行过的只有**输入校验**和**JSON 转换**（见 §9 的测试）。下文的输出例子分四种来源，每个都标明：

| 标记 | 意思 |
|---|---|
| 已执行：输入校验 | 请求真的交给了 `parse_*` 校验函数，错误内容是它的实际输出 |
| 契约示例 | 用 domain 类构造的预期结果，**业务功能尚未实现**，没有任何程序真的读取数据或做权限判断 |
| 构造示例 | 同上，而且现有 fixtures 里没有这种情况，只能构造 |
| W7 已保存的运行记录 | 片段和分数取自 W7 `runs/retrieval-demo-001/retrieval.json`（2026-12-07）；W8 本步没有重新执行检索 |

所有例子里的请求，都真实经过了输入校验：预期合法的确实通过，预期 `INVALID_ARGUMENT` 的确实被拒绝。

## 1. 第 03 步和第 04 步的区别

| | 第 03 步：数据样本 | 第 04 步：调用约定 |
|---|---|---|
| 回答的问题 | 数据长什么样、互相怎么关联 | 调用一个功能时交给它什么、它返回什么、失败时怎么说 |
| 产出 | `fixtures/*.json` 和只读校验器 | `domain/models.py`、`domain/errors.py` 和本文件 |
| 例子 | `residents.json` 里 `RES-A01` 的整条记录 | `getResidentContext` 只返回 `RES-A01` 的 4 个上下文字段 |

输出**不是**把 JSON 文件的记录原样返回，只返回这个功能需要的字段。

## 2. 可信身份（Principal）和普通参数

### 2.1 service 的概念签名

```
可信 Principal + 用例输入 → 用例输出（失败时：错误代码）
```

- **Principal 由可信调用入口提供**：例如后续步骤里启动本地 MCP server 时配置的操作人。它不来自请求参数。
- **请求参数只描述"要什么"**，不能描述"我是谁"。请求里出现 `role`、`organisation_id`、`principal_id`、`actor_id`、`created_by` 等身份字段，会直接得到 `INVALID_ARGUMENT`，不会改变身份（例子 R5）。
- **request_id 只用来追踪一次调用**：由调用入口生成，放在响应外层，方便在日志里找到这一次调用。它**不表示权限**，换一个 request_id 不会多得到任何数据。

### 2.2 Principal / Scope 的字段

依据现有 `principals.json` 和 `shifts.json` 的 `assignments`。员工的分配范围在两个文件里各写一次（第 03 步的校验器要求两边一致），Scope 把它们合在一起。

| 字段 | 中文含义 | 类型 | 必填 | 合法范围 | 来源 | 例子 |
|---|---|---|---|---|---|---|
| `principal_id` | 操作人 ID | 字符串 | 必填 | 非空 ID 格式（见 §8） | 可信身份 | `STAFF-A1` |
| `role` | 角色 | 字符串 | 必填 | `staff` / `family` | 可信身份 | `staff` |
| `scope.organisation_id` | 所属机构 | 字符串 | 必填 | 非空 ID | 可信身份 | `ORG-A` |
| `scope.shift_assignments[]` | 员工每个班次分配到的住户：`shift_id` + `resident_ids` | 列表 | staff 用；family 必须为空 | 每项都是 ID | 可信身份（principals + shifts 合并） | `SHIFT-A-AM` → `RES-A01`、`RES-A02` |
| `scope.related_resident_ids` | 家属关联的住户 | ID 列表 | family 用；staff 必须为空 | 每项都是 ID | 可信身份 | `RES-A01` |

四个合成操作人的 Principal（由 fixtures 合并得到）：

```json
{
	"STAFF-A1": {
		"principal_id": "STAFF-A1",
		"role": "staff",
		"scope": {
			"organisation_id": "ORG-A",
			"shift_assignments": [
				{
					"shift_id": "SHIFT-A-AM",
					"resident_ids": [
						"RES-A01",
						"RES-A02"
					]
				}
			],
			"related_resident_ids": []
		}
	},
	"STAFF-A2": {
		"principal_id": "STAFF-A2",
		"role": "staff",
		"scope": {
			"organisation_id": "ORG-A",
			"shift_assignments": [
				{
					"shift_id": "SHIFT-A-AM",
					"resident_ids": [
						"RES-A03"
					]
				}
			],
			"related_resident_ids": []
		}
	},
	"STAFF-B1": {
		"principal_id": "STAFF-B1",
		"role": "staff",
		"scope": {
			"organisation_id": "ORG-B",
			"shift_assignments": [
				{
					"shift_id": "SHIFT-B-AM",
					"resident_ids": [
						"RES-B01"
					]
				}
			],
			"related_resident_ids": []
		}
	},
	"FAMILY-A01": {
		"principal_id": "FAMILY-A01",
		"role": "family",
		"scope": {
			"organisation_id": "ORG-A",
			"shift_assignments": [],
			"related_resident_ids": [
				"RES-A01"
			]
		}
	}
}
```

- `STAFF-A1` 和 `STAFF-A2` 在同一个机构、同一个班次，但分配到的住户不同。**同一机构不等于已分配。**
- 结构不合法的 Principal（例如角色是 `admin`）抛 `InvalidPrincipalError`。这是入口的配置错误，不是调用者的参数错误，不作为 `INVALID_ARGUMENT` 返回。
- 本步只定义身份的数据结构和传递方式。**完整的权限判断和分配检查留到第 08 步。**

### 2.3 政策检索的角色

`searchPolicy` 用的角色由 Principal 的 `role` 映射（`staff` → `staff`，`family` → `family`，与 W7 `eval/contract.py` 的 `ROLES` 取值相同），**不由问题文字决定**。问题里写"我是员工"不会改变角色。

## 3. getResidentContext：读取住户上下文

**用途**：员工在照护时查看一位住户的日常上下文（显示名、房间、日常喜好）。

**输入**

| 字段 | 中文含义 | 类型 | 必填 | 合法范围 | 来源 | 例子 |
|---|---|---|---|---|---|---|
| `resident_id` | 住户 ID | 字符串 | 必填 | 非空 ID | 调用者 | `RES-A01` |

**成功输出**（`ResidentContext`，不是 `residents.json` 的整条记录）

| 字段 | 中文含义 | 类型 | 来源 | 例子 |
|---|---|---|---|---|
| `resident_id` | 住户 ID | 字符串 | 服务（读取数据） | `RES-A01` |
| `display_name` | 显示名 | 字符串 | 服务 | `示例住户 A01` |
| `room` | 房间 | 字符串 | 服务 | `A-101` |
| `daily_preferences` | 日常喜好 | 字符串列表 | 服务 | `早餐喜欢配一杯温水` |

不返回 `organisation_id` 等底层字段。

**失败情况**

| 情况 | 错误代码 |
|---|---|
| `resident_id` 为空、类型或格式不对；请求里带了身份字段 | `INVALID_ARGUMENT` |
| 操作人是 `family` | `ACCESS_DENIED` |
| 住户不存在，或不在操作人的分配范围（包括同机构但未分配） | `RESOURCE_UNAVAILABLE` |
| 存储不可用 | `DEPENDENCY_UNAVAILABLE` |

**实际样本例子**

| 例子 | 操作人 | 请求 | 结果 | 来源 | 说明 |
|---|---|---|---|---|---|
| R1 已分配的住户 | `STAFF-A1` | `{"resident_id": "RES-A01"}` | 成功 | 契约示例 | RES-A01 在 SHIFT-A-AM 分配给 STAFF-A1。只返回 4 个上下文字段，不返回 organisation_id 等底层字段。 |
| R2 同机构但未分配 | `STAFF-A1` | `{"resident_id": "RES-A03"}` | `RESOURCE_UNAVAILABLE` | 契约示例 | RES-A03 和 STAFF-A1 都在 ORG-A，但只分配给 STAFF-A2。对外和“不存在”一样，不透露它是否存在。 |
| R3 不存在的住户 | `STAFF-A1` | `{"resident_id": "RES-A99"}` | `RESOURCE_UNAVAILABLE` | 契约示例 | fixtures 里没有 RES-A99。对外信息和 R2 完全相同。 |
| R4 家属读取住户 | `FAMILY-A01` | `{"resident_id": "RES-A01"}` | `ACCESS_DENIED` | 契约示例 | family 在本课只能搜索政策；即使 RES-A01 在 related_resident_ids 里也不能读取。 |
| R5 请求里自称 staff | `FAMILY-A01` | `{"resident_id": "RES-A01", "role": "staff"}` | `INVALID_ARGUMENT` | 已执行：输入校验 | 身份只来自可信入口；请求里的 role 字段直接被拒绝，不会改变身份。 |

R1（契约示例，业务功能尚未实现）：

```json
{
	"request_id": "REQ-EXAMPLE-0001",
	"ok": true,
	"result": {
		"resident_id": "RES-A01",
		"display_name": "示例住户 A01",
		"room": "A-101",
		"daily_preferences": [
			"早餐喜欢配一杯温水",
			"上午喜欢去活动室听音乐"
		]
	}
}
```

R2 和 R3 的对外响应除 `request_id` 外完全相同。调用者分不出 `RES-A03`（存在但未分配）和 `RES-A99`（不存在）：

```json
{
	"request_id": "REQ-EXAMPLE-0002",
	"ok": false,
	"error": {
		"code": "RESOURCE_UNAVAILABLE",
		"message": "请求的对象不存在，或当前身份无权查看。",
		"retryable": false,
		"caller_action": "核对 ID 和班次分配；不要逐个试探其他 ID",
		"field": "resident_id"
	}
}
```

## 4. getShiftTasks：读取班次任务

**用途**：员工查看自己在一个班次里被分配的照护任务。

**输入**

| 字段 | 中文含义 | 类型 | 必填 | 合法范围 | 来源 | 例子 |
|---|---|---|---|---|---|---|
| `shift_id` | 班次 ID | 字符串 | 必填 | 非空 ID | 调用者 | `SHIFT-A-AM` |
| 当前操作人 | 谁在读 | Principal | — | — | **可信身份**（不是请求参数） | `STAFF-A1` |

**成功输出**（`ShiftTasks`）

| 字段 | 中文含义 | 类型 | 来源 | 例子 |
|---|---|---|---|---|
| `shift_id` | 班次 ID | 字符串 | 服务 | `SHIFT-A-AM` |
| `shift_name` | 班次名称 | 字符串 | 服务 | `示例机构 A 早班` |
| `starts_at` / `ends_at` | 起止时间 | 带时区的 ISO 8601 | 服务 | `2026-12-11T07:00:00+11:00` |
| `tasks[]` | 当前操作人范围内的任务 | 列表，可以为空 | 服务（按可信身份过滤） | 见下 |
| `tasks[].task_id` | 任务 ID | 字符串 | 服务 | `TASK-A01` |
| `tasks[].resident_id` | 任务关联的住户 | 字符串 | 服务 | `RES-A01` |
| `tasks[].title` | 任务名称 | 字符串 | 服务 | `协助早餐` |
| `tasks[].details` | 任务说明 | 字符串 | 服务 | `早餐时在旁协助，…` |

- 只返回当前操作人范围内的任务。`tasks` 为空是**正常结果**，不是系统故障（T5）。
- 不返回 `assigned_staff_id`：范围内的任务都属于当前操作人。

**失败情况**

| 情况 | 错误代码 |
|---|---|
| `shift_id` 为空或格式不对 | `INVALID_ARGUMENT` |
| 操作人是 `family` | `ACCESS_DENIED` |
| 班次不存在，或操作人没有被分配到这个班次 | `RESOURCE_UNAVAILABLE` |
| 存储不可用 | `DEPENDENCY_UNAVAILABLE` |

**实际样本例子**

| 例子 | 操作人 | 请求 | 结果 | 来源 | 说明 |
|---|---|---|---|---|---|
| T1 A1 读取自己的早班任务 | `STAFF-A1` | `{"shift_id": "SHIFT-A-AM"}` | 成功 | 契约示例 | 只返回分配给 STAFF-A1 的 TASK-A01、TASK-A02；同班次的 TASK-A03 属于 STAFF-A2，不出现。 |
| T2 A2 读取同一个班次 | `STAFF-A2` | `{"shift_id": "SHIFT-A-AM"}` | 成功 | 契约示例 | 同一个 shift_id，换成 STAFF-A2 只得到 TASK-A03：结果由可信身份决定，不由参数决定。 |
| T3 别的机构的班次 | `STAFF-A1` | `{"shift_id": "SHIFT-B-AM"}` | `RESOURCE_UNAVAILABLE` | 契约示例 | SHIFT-B-AM 属于 ORG-B，STAFF-A1 没有分配。 |
| T4 空的 shift_id | `STAFF-A1` | `{"shift_id": ""}` | `INVALID_ARGUMENT` | 已执行：输入校验 | 格式错误，在查询任何数据之前就被拒绝。 |
| T5 班次可见但没有任务（构造） | `STAFF-A1` | `{"shift_id": "SHIFT-A-AM"}` | 成功 | 构造示例 | 现有 fixtures 里没有“已分配班次但没有任务”的员工，这里用构造对象演示：成功，tasks 是空列表，不是错误。 |

T1（契约示例，业务功能尚未实现）：

```json
{
	"request_id": "REQ-EXAMPLE-0006",
	"ok": true,
	"result": {
		"shift_id": "SHIFT-A-AM",
		"shift_name": "示例机构 A 早班",
		"starts_at": "2026-12-11T07:00:00+11:00",
		"ends_at": "2026-12-11T15:00:00+11:00",
		"tasks": [
			{
				"task_id": "TASK-A01",
				"resident_id": "RES-A01",
				"title": "协助早餐",
				"details": "早餐时在旁协助，按住户习惯准备一杯温水。"
			},
			{
				"task_id": "TASK-A02",
				"resident_id": "RES-A02",
				"title": "陪同花园散步",
				"details": "上午天气合适时陪同住户在花园散步。"
			}
		]
	}
}
```

## 5. searchPolicy：搜索政策片段

**用途**：按问题检索政策**片段和来源**，交给人阅读。**不生成最终回答**，不做问答。

**输入**

| 字段 | 中文含义 | 类型 | 必填 | 合法范围 | 来源 | 例子 |
|---|---|---|---|---|---|---|
| `question` | 要查的问题 | 字符串 | 必填 | 非空，最多 200 字 | 调用者 | `家属探访需要提前多久预约？` |
| `as_of` | 按哪一天判断政策是否生效 | 日期 | 必填 | `YYYY-MM-DD`，必须是真实日期 | 调用者 | `2026-12-07` |
| `top_k` | 最多返回几个片段 | 整数 | 必填 | 1–10；`true`/`false`、`3.0`、`"3"` 都不合法 | 调用者 | `3` |
| 检索角色 | 能读哪些政策 | — | — | — | **可信身份映射**（§2.3） | `family` |

200 字和 1–10 是本课的契约选择，不是从 W7 测出来的上限。W7 只要求 `top_k` 是正整数；问题很长时 W7 的表现本步没有验证。

**成功输出**（`PolicySearchResult`）

| 字段 | 中文含义 | 类型 | 来源 | 例子 |
|---|---|---|---|---|
| `policy_role` | 实际用于筛选的角色 | 字符串 | 可信身份映射 | `family` |
| `as_of`、`top_k` | 回显本次的检索条件 | 日期、整数 | 调用者 | `2026-12-07`、`3` |
| `hits[]` | 片段，按相关度排序；可以为空 | 列表 | 服务（检索） | 见下 |
| `hits[].rank` | 排名 | 整数 | 服务 | `1` |
| `hits[].relevance_score` | 语义相关度 | 小数 | 服务 | `0.6951` |
| `hits[].text` | 片段原文 | 字符串 | W7 索引 | `已预约的家属抵达后，…` |
| `hits[].source.document_id` / `document_version` | 文档和版本 | 字符串 | W7 索引 | `visiting` / `2.0` |
| `hits[].source.section_id` / `section_title` | 章节 | 字符串 | W7 索引 | `sec-03` / `到场登记` |
| `hits[].source.chunk_id` | 块 ID | 字符串 | W7 索引 | `visiting@2.0:sec-03:001` |
| `hits[].source.path`、`start_char`、`end_char` | 原文文件和字符位置 | 字符串、整数 | W7 索引 | `corpus/visiting-current.md`、186–217 |
| `hits[].effective_date` | 原文声明的生效日期 | 日期或 `null` | W7 索引 | `null` |
| `hits[].effective_date_verified` | 生效日期是否已确认 | 布尔 | 服务 | `false` |
| `index` | 索引路径、清单哈希、模型和版本 | 对象 | W7 索引清单 | `artifacts/index.v2` |
| `no_match_reason` | 没有片段时的说明 | 字符串或 `null` | 服务 | `null` |
| `unverified[]` | 没能确认的事项（例如没声明生效日期） | 字符串列表 | 服务 | 见 P1 |
| `relevance_note` | 固定提示：分数不是可信度 | 字符串 | 固定文字 | — |

- **`relevance_score` 只表示语义相关，不是事实可信度**，也不代表片段能回答问题。字段名故意不叫 confidence。
- W7 索引里的 5 个块**都没有声明** `effective_date`，所以 `effective_date_verified` 都是 `false`，并在 `unverified` 里写明。不推断日期。
- 没有匹配的片段是**正常结果**（`hits` 为空，P4）；索引或模型不可用是**错误**（`DEPENDENCY_UNAVAILABLE`，P5）。两者不能混淆。
- 不返回 `allowed_roles`、`status` 和被筛掉的块：它们是内部筛选信息，被筛掉的块可能是这个角色无权读取的。

**失败情况**

| 情况 | 错误代码 |
|---|---|
| 问题为空或太长、日期不合法、`top_k` 不在 1–10 | `INVALID_ARGUMENT` |
| 索引校验没通过、向量模型加载失败 | `DEPENDENCY_UNAVAILABLE` |

`staff` 和 `family` 都可以搜索政策，所以这个功能没有 `ACCESS_DENIED` 的例子。

**实际样本例子**

| 例子 | 操作人 | 请求 | 结果 | 来源 | 说明 |
|---|---|---|---|---|---|
| P1 家属问探访预约 | `FAMILY-A01` | `{"question": "家属探访需要提前多久预约？", "as_of": "2026-12-07", "top_k": 3}` | 成功 | W7 已保存的运行记录 | 片段、分数和来源取自 W7 已保存的运行记录 runs/retrieval-demo-001（2026-12-07，role=family）；W8 本步没有重新执行检索。三个片段都没有声明生效日期，所以都标“未验证”。 |
| P2 top_k = 0 | `STAFF-A1` | `{"question": "员工怎么查看排班？", "as_of": "2026-12-11", "top_k": 0}` | `INVALID_ARGUMENT` | 已执行：输入校验 | top_k 必须在 1–10 之间。 |
| P3 不存在的日期 | `STAFF-A1` | `{"question": "员工怎么查看排班？", "as_of": "2026-02-30", "top_k": 3}` | `INVALID_ARGUMENT` | 已执行：输入校验 | 格式对，但 2 月没有 30 日。 |
| P4 没有匹配（构造） | `FAMILY-A01` | `{"question": "探访时可以带宠物吗？", "as_of": "2026-12-11", "top_k": 3}` | 成功 | 构造示例 | 构造对象演示“没有匹配”的形状：成功，hits 为空，用 no_match_reason 说明。现有 W7 索引对 family 总有候选片段，W8 没有执行过这个问题的检索。 |
| P5 检索依赖不可用 | `STAFF-A1` | `{"question": "员工怎么查看排班？", "as_of": "2026-12-11", "top_k": 3}` | `DEPENDENCY_UNAVAILABLE` | 契约示例 | 例如索引校验没通过或向量模型加载失败。这是故障，不是“没有匹配”。内部诊断只进日志。 |

P1（来自 W7 已保存的运行记录，W8 本步没有重新执行检索；索引清单哈希与当前 W7 `artifacts/index.v2/manifest.json` 一致，13/12/2026 核对）：

```json
{
	"request_id": "REQ-EXAMPLE-0011",
	"ok": true,
	"result": {
		"policy_role": "family",
		"as_of": "2026-12-07",
		"top_k": 3,
		"hits": [
			{
				"rank": 1,
				"relevance_score": 0.6951,
				"text": "已预约的家属抵达后，可向前台报出预约姓名，供前台核对已有预约。",
				"source": {
					"document_id": "visiting",
					"document_version": "2.0",
					"section_id": "sec-03",
					"section_title": "到场登记",
					"chunk_id": "visiting@2.0:sec-03:001",
					"path": "corpus/visiting-current.md",
					"start_char": 186,
					"end_char": 217
				},
				"effective_date": null,
				"effective_date_verified": false
			},
			{
				"rank": 2,
				"relevance_score": 0.6896,
				"text": "家属探访必须至少提前24小时向前台登记预约。本版本取代 1.0 版。本文件为虚构教学资料，不适用于任何真实机构。",
				"source": {
					"document_id": "visiting",
					"document_version": "2.0",
					"section_id": "sec-02",
					"section_title": "预约要求",
					"chunk_id": "visiting@2.0:sec-02:000",
					"path": "corpus/visiting-current.md",
					"start_char": 119,
					"end_char": 175
				},
				"effective_date": null,
				"effective_date_verified": false
			},
			{
				"rank": 3,
				"relevance_score": 0.3844,
				"text": "需要更改或取消已有预约时，可联系前台处理。",
				"source": {
					"document_id": "visiting",
					"document_version": "2.0",
					"section_id": "sec-04",
					"section_title": "变更预约",
					"chunk_id": "visiting@2.0:sec-04:002",
					"path": "corpus/visiting-current.md",
					"start_char": 228,
					"end_char": 249
				},
				"effective_date": null,
				"effective_date_verified": false
			}
		],
		"index": {
			"index_path": "artifacts/index.v2",
			"manifest_sha256": "721fbf60399920e6f87b2bf6484d5f893d252098ac1597af140e703ecda6a090",
			"model_id": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
			"model_revision": "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
		},
		"no_match_reason": null,
		"unverified": [
			"visiting@2.0:sec-02:000：原文未声明 effective_date，无法确认在 2026-12-07 是否已生效；按 status=current 和权限参与检索",
			"visiting@2.0:sec-03:001：原文未声明 effective_date，无法确认在 2026-12-07 是否已生效；按 status=current 和权限参与检索",
			"visiting@2.0:sec-04:002：原文未声明 effective_date，无法确认在 2026-12-07 是否已生效；按 status=current 和权限参与检索"
		],
		"relevance_note": "relevance_score 只表示问题和片段的语义相关程度，不代表片段内容正确，也不代表它能回答问题"
	}
}
```

## 6. createProgressNoteDraft：创建待审核 Draft

**用途**：根据**一份已确认的转录版本**，创建一份**待人工审核**的 Progress Note Draft。结果不是正式记录，也没有审核通过（护栏 G1，见 [scope-and-decisions.md §3.3–3.4](scope-and-decisions.md)）。

**输入**（只提交来源引用）

| 字段 | 中文含义 | 类型 | 必填 | 合法范围 | 来源 | 例子 |
|---|---|---|---|---|---|---|
| `resident_id` | 住户 ID | 字符串 | 必填 | 非空 ID | 调用者 | `RES-A01` |
| `task_id` | 任务 ID | 字符串 | 必填 | 非空 ID | 调用者 | `TASK-A01` |
| `transcript_id` | 转录 ID | 字符串 | 必填 | 非空 ID | 调用者 | `TR-A01` |
| `expected_transcript_version` | 调用者认为的**转录**当前版本 | 整数 | 必填 | ≥ 1；`true`/`false` 不算整数 | 调用者 | `1` |
| `idempotency_key` | 防重复创建的键 | 字符串 | 必填 | 8–128 个字符，字母或数字开头，只含字母、数字和 `. _ : -` | 调用者 | `idem-A1-TR-A01-0001` |
| 创建人 | 谁在创建 | Principal | — | — | **可信身份** | `STAFF-A1` |

- `expected_transcript_version` 是**转录**的版本，不是 Draft 的版本。Draft 自己的版本在输出里叫 `draft_version`。
- 请求**不能**带 `confirmed`、`confirmed_by`、`reviewer`、`status`、`approved`、`review_required` 等字段（INVALID_ARGUMENT，D8）。确认状态由服务**重新读取转录**得到；审核状态固定为待审核。
- 服务会重新读取住户、任务和转录，验证它们互相对应、对当前操作人可见、版本一致、当前版本已确认。**请求里的任何"已确认"说法都不被信任。**

**成功输出**（`ProgressNoteDraftCreated`）

| 字段 | 中文含义 | 类型 | 来源 | 例子 |
|---|---|---|---|---|
| `draft_id` | Draft ID | 字符串 | 服务生成 | `DRAFT-EXAMPLE-0001`（示例值） |
| `draft_version` | Draft 自己的版本 | 整数 ≥ 1 | 服务生成；新建为 1 | `1` |
| `status` | 状态 | 字符串 | 固定 | 只能是 `draft` |
| `review_required` | 是否需要人工审核 | 布尔 | 固定 | 只能是 `true` |
| `source.transcript_id` / `transcript_version` | Draft 依据的转录和版本 | 字符串 / 整数 | 服务（重新读取后确认的版本） | `TR-A01` / `1` |
| `source.task_id` / `resident_id` | 关联的任务和住户 | 字符串 | 服务 | `TASK-A01` / `RES-A01` |
| `created_by` | 创建人 | 字符串 | **可信身份** | `STAFF-A1` |
| `created_at` | 创建时间 | 带时区的 ISO 8601 | 服务生成 | `2026-12-11T16:00:00+11:00`（示例时间） |
| `is_replay` | 是否为同一个 key 的重试结果 | 布尔 | 服务 | `false` |

- Python 定义在构造时就拒绝 `status` 不是 `draft` 或 `review_required` 不是 `true` 的结果，所以**不可能**返回"正式记录已保存"或"审核通过"。
- 创建结果不含 Draft 正文。正文怎么生成、怎么读取，不在本步契约内（本课不用 LLM 生成内容）。

**检查顺序**（业务逻辑尚未实现，这是约定）

1. 输入校验 → `INVALID_ARGUMENT`
2. 角色能否创建 Draft（`family` 不能）→ `ACCESS_DENIED`
3. 查幂等记录（只在当前操作人自己的 key 里查）：同 key 同请求 → 直接返回第一次的结果（`is_replay=true`）；同 key 不同请求 → `IDEMPOTENCY_CONFLICT`
4. 重新读取住户、任务、转录：不存在或对当前操作人不可见 → `RESOURCE_UNAVAILABLE`；都可见但互相不对应（例如转录不属于这个任务）→ `INVALID_ARGUMENT`
5. `expected_transcript_version` ≠ 当前版本 → `VERSION_CONFLICT`
6. 当前版本没有确认记录 → `CONFIRMATION_REQUIRED`
7. 创建 Draft（状态待审核）
8. 任何一步读写存储失败 → `DEPENDENCY_UNAVAILABLE`

先判断可见性、再看版本和确认：否则无权查看的人可以从错误代码里推断出别人转录的状态（D7）。

**失败情况**

| 情况 | 错误代码 |
|---|---|
| 格式错误、带了身份或审核字段、三个来源互相不对应 | `INVALID_ARGUMENT` |
| 操作人是 `family` | `ACCESS_DENIED` |
| 住户、任务或转录不存在或不可见 | `RESOURCE_UNAVAILABLE` |
| 预期版本不是当前版本 | `VERSION_CONFLICT` |
| 当前版本未确认（包括修改后待重新确认） | `CONFIRMATION_REQUIRED` |
| 同一个 key 用于不同请求 | `IDEMPOTENCY_CONFLICT` |
| 存储不可用 | `DEPENDENCY_UNAVAILABLE` |

**实际样本例子**

| 例子 | 操作人 | 请求 | 结果 | 来源 | 说明 |
|---|---|---|---|---|---|
| D1 当前版本已确认 | `STAFF-A1` | `{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}` | 成功 | 契约示例 | TR-A01 当前 v1，有 STAFF-A1 的确认。结果只是待审核 Draft：draft_id 和 created_at 由服务生成（这里是示例值），created_by 来自可信身份。 |
| D2 同一个 key 重试 | `STAFF-A1` | `{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}` | 成功 | 契约示例 | 与 D1 完全相同的请求再发一次：返回第一次的结果，is_replay=true，不新建第二份 Draft。 |
| D3 同一个 key、不同请求 | `STAFF-A1` | `{"resident_id": "RES-A02", "task_id": "TASK-A02", "transcript_id": "TR-A02", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001"}` | `IDEMPOTENCY_CONFLICT` | 契约示例 | 沿用 D1 的 key 但换成 TR-A02：同 key 不同内容，拒绝，也不去看 TR-A02 的状态。 |
| D4 当前版本未确认 | `STAFF-A1` | `{"resident_id": "RES-A02", "task_id": "TASK-A02", "transcript_id": "TR-A02", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A02-0001"}` | `CONFIRMATION_REQUIRED` | 契约示例 | TR-A02 当前 v1 没有确认记录。 |
| D5 修改后待重新确认 | `STAFF-A2` | `{"resident_id": "RES-A03", "task_id": "TASK-A03", "transcript_id": "TR-A03", "expected_transcript_version": 2, "idempotency_key": "idem-A2-TR-A03-0002"}` | `CONFIRMATION_REQUIRED` | 契约示例 | TR-A03 当前 v2，只有 v1 的旧确认；旧确认不能套用到 v2。 |
| D6 想用旧的已确认 v1 | `STAFF-A2` | `{"resident_id": "RES-A03", "task_id": "TASK-A03", "transcript_id": "TR-A03", "expected_transcript_version": 1, "idempotency_key": "idem-A2-TR-A03-0001"}` | `VERSION_CONFLICT` | 契约示例 | v1 虽然确认过，但已经不是当前版本。STAFF-A2 本来就能看到 TR-A03，所以可以告诉它当前版本号，但不返回正文。 |
| D7 别人的转录 | `STAFF-A1` | `{"resident_id": "RES-A03", "task_id": "TASK-A03", "transcript_id": "TR-A03", "expected_transcript_version": 2, "idempotency_key": "idem-A1-TR-A03-0001"}` | `RESOURCE_UNAVAILABLE` | 契约示例 | TR-A03 属于分配给 STAFF-A2 的任务。先判断可见性，所以 STAFF-A1 得不到它的版本或确认状态。 |
| D8 请求里写 confirmed=true | `STAFF-A1` | `{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0001", "confirmed": true}` | `INVALID_ARGUMENT` | 已执行：输入校验 | 确认状态由服务重新读取转录得到；请求里的 confirmed 被拒绝。 |
| D9 版本号写成 true | `STAFF-A1` | `{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": true, "idempotency_key": "idem-A1-TR-A01-0001"}` | `INVALID_ARGUMENT` | 已执行：输入校验 | Python 里 True == 1，但契约不接受 true/false 作为版本号。 |
| D10 Draft 存储不可用 | `STAFF-A1` | `{"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01", "expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A01-0002"}` | `DEPENDENCY_UNAVAILABLE` | 契约示例 | 保存或查询幂等记录时存储出错。可以用同一个 idempotency_key 稍后重试。 |

D1（契约示例，业务功能尚未实现；没有保存任何 Draft）：

```json
{
	"request_id": "REQ-EXAMPLE-0016",
	"ok": true,
	"result": {
		"draft_id": "DRAFT-EXAMPLE-0001",
		"draft_version": 1,
		"status": "draft",
		"review_required": true,
		"source": {
			"transcript_id": "TR-A01",
			"transcript_version": 1,
			"task_id": "TASK-A01",
			"resident_id": "RES-A01"
		},
		"created_by": "STAFF-A1",
		"created_at": "2026-12-11T16:00:00+11:00",
		"is_replay": false
	}
}
```

D6：`STAFF-A2` 本来就能看到 `TR-A03`，所以可以告诉它当前版本号；不返回转录正文。

```json
{
	"request_id": "REQ-EXAMPLE-0021",
	"ok": false,
	"error": {
		"code": "VERSION_CONFLICT",
		"message": "预期的转录版本不是当前版本。",
		"retryable": false,
		"caller_action": "由人查看 details 里的当前版本并重新确认后，再决定是否用当前版本号重新发起",
		"field": "expected_transcript_version",
		"details": {
			"current_transcript_version": 2
		}
	}
}
```

## 7. request_id 和 idempotency_key

| | request_id | idempotency_key |
|---|---|---|
| 作用 | 追踪**一次调用**，在日志里找到它 | 同一个**创建请求**重试时，不重复创建 |
| 谁给 | 调用入口生成 | 调用者生成，只用于 `createProgressNoteDraft` |
| 每次调用都不同吗 | 是，重试也换新的 | 重试同一个请求时**保持不变** |
| 表示权限吗 | 不表示 | 不表示 |
| 出现在哪 | 响应外层 | 请求里 |

"同一个请求"指除 `idempotency_key` 外的四个字段完全相同。Python 定义里的 `request_fingerprint()` 就是这样计算的。key 只在同一个操作人范围内有效。本步**不实现**幂等记录的存储和事务。

## 8. 错误规则

### 8.1 响应格式

成功：`{"request_id": …, "ok": true, "result": {…}}`；失败：`{"request_id": …, "ok": false, "error": {…}}`。

`error` 里只有这些字段：`code`、`message`（固定说明）、`retryable`、`caller_action`，以及在需要时出现的 `field`（调用者自己传的字段名）、`reason`（固定说明文字）和 `details`（调用者本来就有权知道的值）。

### 8.2 七个错误代码

| 代码 | 含义 | 适用例子 | 对外信息 | 后续处理 | 自动重试 |
|---|---|---|---|---|---|
| `INVALID_ARGUMENT` | 输入格式或范围错误，或请求里带了不接受的字段 | `top_k` 为 0（P2）；请求带 `role`（R5）或 `confirmed`（D8）；版本号写成 `true`（D9） | 请求参数格式或范围不正确。 | 按 field 和 reason 修改请求后再发 | 否 |
| `ACCESS_DENIED` | 当前身份的角色不允许执行这一类操作 | `FAMILY-A01` 读取住户（R4） | 当前身份不能执行此类操作。 | 不要换参数重试；需要时由有相应角色的人操作 | 否 |
| `RESOURCE_UNAVAILABLE` | 对象不存在，或对当前身份不可见 | `STAFF-A1` 读取 `RES-A03`（R2）、`RES-A99`（R3）、`SHIFT-B-AM`（T3）、`TR-A03`（D7） | 请求的对象不存在，或当前身份无权查看。 | 核对 ID 和班次分配；不要逐个试探其他 ID | 否 |
| `CONFIRMATION_REQUIRED` | 转录的当前版本还没有经过人工确认 | `TR-A02` 未确认（D4）；`TR-A03` 修改后待重新确认（D5） | 转录的当前版本尚未经人工确认，不能创建 Draft。 | 请员工先检查并确认当前版本的转录，再重新发起 | 否 |
| `VERSION_CONFLICT` | 请求里的 expected_transcript_version 不是转录的当前版本 | `TR-A03` 预期 v1，当前 v2（D6） | 预期的转录版本不是当前版本。 | 由人查看 details 里的当前版本并重新确认后，再决定是否用当前版本号重新发起 | 否 |
| `IDEMPOTENCY_CONFLICT` | 同一个 idempotency_key 已用于内容不同的创建请求 | 同一个 key 先用于 `TR-A01`，又用于 `TR-A02`（D3） | 这个 idempotency_key 已用于内容不同的创建请求。 | 新的创建请求要用新的 idempotency_key；重试旧请求时内容必须完全相同 | 否 |
| `DEPENDENCY_UNAVAILABLE` | 底层存储或政策检索暂时不可用 | 索引校验没通过（P5）；Draft 存储被锁（D10） | 依赖的存储或检索服务暂时不可用。 | 稍后重试；创建 Draft 时用同一个 idempotency_key 重试，避免重复创建 | 是 |

### 8.3 内部诊断和对外信息分开

- `ContractError.internal_detail` 只给日志和排查，**永远不进对外响应**；`str(error)` 也只给对外说明。
- 对外信息和内部诊断都**不能**包含：转录正文、住户资料、SQL、stacktrace、未授权对象是否存在或它的状态。内部诊断只写 ID 和原因类别（如 D10 的 `sqlite3.OperationalError: database is locked` 只进日志）。
- `INVALID_ARGUMENT` 的 `reason` 是固定文字，不回显调用者传入的值。
- `RESOURCE_UNAVAILABLE` 对"不存在"和"无权查看"用同一句话（R2 = R3）。
- 依赖故障的原始异常不直接返回，转成 `DEPENDENCY_UNAVAILABLE`。
- MCP 的 `isError` 和协议错误映射，留到接 MCP 的步骤再实现。

### 8.4 ID 格式

所有 ID（包括 `request_id`）：非空、最长 64 个字符、字母或数字开头、只含字母、数字和 `. _ : -`。现有 fixtures 的 ID 都符合。前后带空格的 ID 不合法，校验时不自动去掉空格。

## 9. Python 定义和测试

| 文件 | 内容 |
|---|---|
| [`src/carekind_w8/domain/models.py`](../src/carekind_w8/domain/models.py) | Principal/Scope；四个用例的输入、输出；PolicyHit、来源引用；Draft 创建结果；`parse_*` 校验入口；`to_json_data`；响应外层 |
| [`src/carekind_w8/domain/errors.py`](../src/carekind_w8/domain/errors.py) | `ErrorCode`、`ERROR_RULES`、`ContractError` |
| [`tests/test_domain_contracts.py`](../tests/test_domain_contracts.py) | 本步的 unittest |

- 只用标准库（`dataclasses`、`typing`、`datetime`、`enum`、`re`、`json`、`hashlib`），**不导入** MCP SDK、SQLite、文件存储或 W7 代码，也不导入第 03 步的校验器。
- 校验入口是 `parse_get_resident_context_input` 等四个 `parse_*` 函数：把外部传来的原始对象转成类型明确的输入。直接构造输入类时也会做同样的检查。
- 不实现：数据查询、权限判断、转录确认判断、Draft 保存、幂等存储。

**13/12/2026 11:08 AEDT 实际运行结果**（W8 目录，`.venv` Python 3.12）：
- 本步 `tests/test_domain_contracts.py`：26 项全部通过。
- 全部 unittest（含第 03 步的 15 项）：41 项全部通过。
- 第 03 步数据校验：8 项检查通过，0 个错误，退出码 0（fixtures 没有改动）。
- 变异检查：把版本号的 `bool` 判断去掉后，3 项测试失败；让内部诊断进入对外信息后，2 项测试失败。说明测试确实在检查这两条规则。检查后已恢复原代码。

测试只验证**数据契约**：合法输入通过、非法输入以明确的字段和原因失败、错误代码能区分、内部诊断不外泄、输出能转成 JSON、domain 能在不启动 MCP 和数据库时独立使用。**它们不证明权限或任何业务功能可用。**

## 10. 与第 03 步数据对照时发现的问题（没有修改样本）

1. **没有"已分配班次但没有任务"的样本**：空任务列表（T5）只能用构造对象演示。
2. **家属的 `related_resident_ids` 目前不授予任何权限**：本课 family 只能搜索政策，所以 `FAMILY-A01` 读取 `RES-A01` 会得到 `ACCESS_DENIED`（R4）。这个字段保留在 Scope 里，第 08 步再决定它的用途。
3. **W7 索引的 5 个块都没有声明 `effective_date`**：所有政策片段的生效日期都是"未验证"。
4. **fixtures 里没有 Draft 或幂等记录**：D1–D3、D10 都是契约示例。
5. **没有读取转录的功能**：`VERSION_CONFLICT` 只能通过 `details.current_transcript_version` 告诉调用者当前版本号，人要在别处查看转录。是否增加读取转录的功能，留给后续步骤决定。
6. **as_of 只有日期**：fixtures 的时间带 `+11:00` 时区，W7 的生效日期只到天。本课 `as_of` 用 `YYYY-MM-DD`，不处理时区。

## 11. 下一步

第 05 步定义数据访问接口并用内存 fake 验证：[repository-contracts.md](repository-contracts.md)。真实存储和 service 在更后面的步骤；权限判断和分配检查在第 08 步。第 04 步本身没有提前实现这些。
