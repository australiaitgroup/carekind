"""W8 第 04 步：四个用例的输入、输出和可信身份（数据契约）。

这里只定义数据长什么样、哪些输入合法；不查询数据、不做权限判断、不判断转录是否已确认、不保存 Draft。
service 的概念签名是：可信 Principal + 用例输入 → 用例输出（失败时抛 ContractError）。
- Principal 由可信调用入口提供，不来自请求参数；请求里出现 role、organisation_id 等身份字段会被拒绝。
- request_id 只用来追踪一次调用，放在响应外层，不表示任何权限。
本模块只用标准库，不导入 MCP SDK、SQLite、文件存储或 W7 代码。
"""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from datetime import date, datetime
from enum import Enum
from typing import Literal

from carekind_w8.domain.errors import ContractError, invalid_argument

# ---- 通用格式约定 ----

ID_MAX_LENGTH: int = 64
# 与 fixtures 里的 ID 一致：字母或数字开头，只含字母、数字和 . _ : -
ID_PATTERN: re.Pattern[str] = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]*")
IDEMPOTENCY_KEY_MIN_LENGTH: int = 8
IDEMPOTENCY_KEY_MAX_LENGTH: int = 128
QUESTION_MAX_LENGTH: int = 200
TOP_K_MIN: int = 1
TOP_K_MAX: int = 10

ROLE_STAFF: str = "staff"
ROLE_FAMILY: str = "family"
Role = Literal["staff", "family"]
# 与 W7 eval/contract.py 的 ROLES 取值相同；domain 不导入 W7，一致性留给后续 bridge 检查
ROLES: tuple[str, ...] = (ROLE_STAFF, ROLE_FAMILY)
# 政策检索用的角色只由可信身份映射，不读问题文字
POLICY_ROLE_BY_PRINCIPAL_ROLE: dict[str, str] = {ROLE_STAFF: "staff", ROLE_FAMILY: "family"}

DRAFT_STATUS: str = "draft"
FIRST_DRAFT_VERSION: int = 1
RELEVANCE_NOTE: str = "relevance_score 只表示问题和片段的语义相关程度，不代表片段内容正确，也不代表它能回答问题"

# 请求里不能出现的字段：身份由可信入口提供；确认和审核状态由服务重新读取或固定
IDENTITY_FIELDS: frozenset[str] = frozenset({
	"role", "organisation_id", "principal_id", "actor", "actor_id", "user_id", "staff_id",
	"created_by", "author_id", "scope",
})
REVIEW_FIELDS: frozenset[str] = frozenset({
	"confirmed", "confirmed_by", "confirmed_at", "reviewer", "reviewed", "review_status",
	"review_required", "approved", "status",
})


# ---- 校验小工具：失败一律抛 INVALID_ARGUMENT，reason 是固定说明，不回显传入的值 ----

def require_id(value: object, field_name: str) -> str:
	if not isinstance(value, str) or value == "":
		raise invalid_argument(field_name, "必须是非空字符串")
	if len(value) > ID_MAX_LENGTH or ID_PATTERN.fullmatch(value) is None:
		raise invalid_argument(field_name, f"ID 格式不对：最长 {ID_MAX_LENGTH} 个字符，字母或数字开头，只含字母、数字和 . _ : -")
	return value


def require_int_at_least(value: object, field_name: str, minimum: int) -> int:
	# bool 是 int 的子类：True 不能被当成版本号 1
	if not isinstance(value, int) or isinstance(value, bool):
		raise invalid_argument(field_name, "必须是整数（true/false 不算整数）")
	if value < minimum:
		raise invalid_argument(field_name, f"必须大于等于 {minimum}")
	return value


def require_text(value: object, field_name: str, max_length: int) -> str:
	if not isinstance(value, str) or value.strip() == "":
		raise invalid_argument(field_name, "必须是非空字符串")
	if len(value) > max_length:
		raise invalid_argument(field_name, f"不能超过 {max_length} 个字符")
	return value


def require_date(value: object, field_name: str) -> date:
	# datetime 是 date 的子类；这里只要日期，不接受带时间的值
	if not isinstance(value, date) or isinstance(value, datetime):
		raise invalid_argument(field_name, "必须是日期（YYYY-MM-DD）")
	return value


def parse_date(value: object, field_name: str) -> date:
	reason = "必须是真实存在的日期，格式 YYYY-MM-DD"
	# 先限定格式：fromisoformat 还接受 20261211 等写法，契约只认 YYYY-MM-DD
	if not isinstance(value, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
		raise invalid_argument(field_name, reason)
	try:
		return date.fromisoformat(value)
	except ValueError as error:
		raise invalid_argument(field_name, reason) from error


def require_id_tuple(value: object, field_name: str) -> tuple[str, ...]:
	if not isinstance(value, tuple):
		raise invalid_argument(field_name, "必须是 ID 的元组")
	return tuple(require_id(item, field_name) for item in value)


def check_request_fields(raw: object, accepted: tuple[str, ...]) -> Mapping[str, object]:
	"""请求只能包含 accepted 里的字段，而且都必须给出。身份和审核字段给出专门的拒绝原因。"""
	if not isinstance(raw, Mapping) or not all(isinstance(key, str) for key in raw):
		raise invalid_argument("(request)", "请求必须是以字段名为键的对象")
	for key in sorted(raw):
		if key in accepted:
			continue
		if key in IDENTITY_FIELDS:
			raise invalid_argument(key, "身份只由可信调用入口提供，请求参数不能指定")
		if key in REVIEW_FIELDS:
			raise invalid_argument(key, "确认和审核状态由服务决定，请求不能指定")
		raise invalid_argument(key, "不是这个功能接受的字段")
	for key in accepted:
		if key not in raw:
			raise invalid_argument(key, "缺少必填字段")
	return raw


# ---- 可信身份 ----

class InvalidPrincipalError(ValueError):
	"""可信入口构造的 Principal 不合法。这是入口的配置错误，不是调用者的参数错误，不能当 INVALID_ARGUMENT 返回。"""


@dataclass(frozen=True)
class ShiftAssignmentScope:
	"""员工在一个班次里被分配到的住户；来自 principals.assigned_shift_ids 和 shifts.assignments。"""

	shift_id: str
	resident_ids: tuple[str, ...]


@dataclass(frozen=True)
class Scope:
	organisation_id: str
	# 员工按班次分配；家属为空
	shift_assignments: tuple[ShiftAssignmentScope, ...] = ()
	# 家属关联的住户；员工为空。本课里它不授予任何读取权限（第 08 步决定）
	related_resident_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Principal:
	"""由可信调用入口提供的操作人身份。这里只检查结构；是否允许某个操作在第 08 步实现。"""

	principal_id: str
	role: Role
	scope: Scope

	def __post_init__(self) -> None:
		try:
			check_principal_shape(self)
		except ContractError as error:
			raise InvalidPrincipalError(f"Principal 结构不合法：{error.field}：{error.reason}") from error


def check_principal_shape(principal: Principal) -> None:
	require_id(principal.principal_id, "principal_id")
	if principal.role not in ROLES:
		raise invalid_argument("role", f"必须是 {' / '.join(ROLES)} 之一")
	scope = principal.scope
	if not isinstance(scope, Scope):
		raise invalid_argument("scope", "必须是 Scope")
	require_id(scope.organisation_id, "scope.organisation_id")
	require_id_tuple(scope.related_resident_ids, "scope.related_resident_ids")
	if not isinstance(scope.shift_assignments, tuple):
		raise invalid_argument("scope.shift_assignments", "必须是 ShiftAssignmentScope 的元组")
	for assignment in scope.shift_assignments:
		if not isinstance(assignment, ShiftAssignmentScope):
			raise invalid_argument("scope.shift_assignments", "必须是 ShiftAssignmentScope 的元组")
		require_id(assignment.shift_id, "scope.shift_assignments.shift_id")
		require_id_tuple(assignment.resident_ids, "scope.shift_assignments.resident_ids")
	# 与 fixtures 一致：每种角色只有自己的范围字段
	if principal.role == ROLE_STAFF and scope.related_resident_ids:
		raise invalid_argument("scope.related_resident_ids", "staff 不使用 related_resident_ids")
	if principal.role == ROLE_FAMILY and scope.shift_assignments:
		raise invalid_argument("scope.shift_assignments", "family 没有班次分配")


def policy_role_for(principal: Principal) -> str:
	return POLICY_ROLE_BY_PRINCIPAL_ROLE[principal.role]


# ---- 1. getResidentContext ----

@dataclass(frozen=True)
class GetResidentContextInput:
	resident_id: str

	def __post_init__(self) -> None:
		require_id(self.resident_id, "resident_id")


def parse_get_resident_context_input(raw: object) -> GetResidentContextInput:
	request = check_request_fields(raw, ("resident_id",))
	return GetResidentContextInput(resident_id=request["resident_id"])


@dataclass(frozen=True)
class ResidentContext:
	"""只放日常照护需要的上下文，不是 residents.json 的整条记录。"""

	resident_id: str
	display_name: str
	room: str
	daily_preferences: tuple[str, ...]


# ---- 2. getShiftTasks ----

@dataclass(frozen=True)
class GetShiftTasksInput:
	shift_id: str

	def __post_init__(self) -> None:
		require_id(self.shift_id, "shift_id")


def parse_get_shift_tasks_input(raw: object) -> GetShiftTasksInput:
	request = check_request_fields(raw, ("shift_id",))
	return GetShiftTasksInput(shift_id=request["shift_id"])


@dataclass(frozen=True)
class ShiftTask:
	task_id: str
	resident_id: str
	title: str
	details: str


@dataclass(frozen=True)
class ShiftTasks:
	"""tasks 只含当前操作人范围内的任务；为空是正常结果，不是错误。"""

	shift_id: str
	shift_name: str
	starts_at: datetime
	ends_at: datetime
	tasks: tuple[ShiftTask, ...]


# ---- 3. searchPolicy ----

@dataclass(frozen=True)
class SearchPolicyInput:
	question: str
	as_of: date
	top_k: int

	def __post_init__(self) -> None:
		require_text(self.question, "question", QUESTION_MAX_LENGTH)
		require_date(self.as_of, "as_of")
		require_int_at_least(self.top_k, "top_k", TOP_K_MIN)
		if self.top_k > TOP_K_MAX:
			raise invalid_argument("top_k", f"必须在 {TOP_K_MIN} 到 {TOP_K_MAX} 之间")


def parse_search_policy_input(raw: object) -> SearchPolicyInput:
	request = check_request_fields(raw, ("question", "as_of", "top_k"))
	return SearchPolicyInput(
		question=request["question"],
		as_of=parse_date(request["as_of"], "as_of"),
		top_k=request["top_k"],
	)


@dataclass(frozen=True)
class PolicySourceRef:
	"""片段在 W7 corpus 里的出处：文档、版本、章节、块，以及在原文里的字符位置。"""

	document_id: str
	document_version: str
	section_id: str
	section_title: str
	chunk_id: str
	path: str
	start_char: int
	end_char: int


@dataclass(frozen=True)
class PolicyHit:
	rank: int
	# 只表示语义相关，不是事实可信度（见 RELEVANCE_NOTE）
	relevance_score: float
	text: str
	source: PolicySourceRef
	effective_date: date | None
	# False = 原文没声明生效日期，无法确认在 as_of 当天是否已生效
	effective_date_verified: bool

	def __post_init__(self) -> None:
		if self.effective_date_verified != (self.effective_date is not None):
			raise ValueError("effective_date_verified 必须与是否有 effective_date 一致")


@dataclass(frozen=True)
class PolicyIndexRef:
	"""检索用的是哪一份索引、哪一个模型，便于复核。"""

	index_path: str
	manifest_sha256: str
	model_id: str
	model_revision: str


@dataclass(frozen=True)
class PolicySearchResult:
	"""只返回片段和来源，不生成最终回答。hits 为空是正常结果。"""

	policy_role: str
	as_of: date
	top_k: int
	hits: tuple[PolicyHit, ...]
	index: PolicyIndexRef
	no_match_reason: str | None
	unverified: tuple[str, ...]
	relevance_note: str = RELEVANCE_NOTE


# ---- 4. createProgressNoteDraft ----

@dataclass(frozen=True)
class CreateProgressNoteDraftInput:
	"""只提交来源引用。确认状态、审核人、Draft 状态都不由请求决定，服务要重新读取来源再验证。"""

	resident_id: str
	task_id: str
	transcript_id: str
	# 调用者认为的转录当前版本；不是 Draft 自己的版本
	expected_transcript_version: int
	idempotency_key: str

	def __post_init__(self) -> None:
		require_id(self.resident_id, "resident_id")
		require_id(self.task_id, "task_id")
		require_id(self.transcript_id, "transcript_id")
		require_int_at_least(self.expected_transcript_version, "expected_transcript_version", 1)
		check_idempotency_key(self.idempotency_key)

	def request_fingerprint(self) -> str:
		"""判断"是不是同一个创建请求"：除 idempotency_key 外的全部字段。同 key 不同指纹 = IDEMPOTENCY_CONFLICT。"""
		content = {
			"resident_id": self.resident_id,
			"task_id": self.task_id,
			"transcript_id": self.transcript_id,
			"expected_transcript_version": self.expected_transcript_version,
		}
		canonical = json.dumps(content, sort_keys=True, separators=(",", ":"))
		return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def check_idempotency_key(value: object) -> str:
	if not isinstance(value, str) or value == "":
		raise invalid_argument("idempotency_key", "必须是非空字符串")
	length_ok = IDEMPOTENCY_KEY_MIN_LENGTH <= len(value) <= IDEMPOTENCY_KEY_MAX_LENGTH
	if not length_ok or ID_PATTERN.fullmatch(value) is None:
		raise invalid_argument(
			"idempotency_key",
			f"长度 {IDEMPOTENCY_KEY_MIN_LENGTH}–{IDEMPOTENCY_KEY_MAX_LENGTH}，字母或数字开头，只含字母、数字和 . _ : -",
		)
	return value


CREATE_DRAFT_FIELDS: tuple[str, ...] = (
	"resident_id", "task_id", "transcript_id", "expected_transcript_version", "idempotency_key",
)


def parse_create_progress_note_draft_input(raw: object) -> CreateProgressNoteDraftInput:
	request = check_request_fields(raw, CREATE_DRAFT_FIELDS)
	return CreateProgressNoteDraftInput(**{name: request[name] for name in CREATE_DRAFT_FIELDS})


@dataclass(frozen=True)
class TranscriptSourceRef:
	"""Draft 依据的那一个转录版本。"""

	transcript_id: str
	transcript_version: int
	task_id: str
	resident_id: str


@dataclass(frozen=True)
class ProgressNoteDraftCreated:
	"""创建结果。只表示"有一份待人工审核的 Draft"：不是正式记录，也没有审核通过。"""

	draft_id: str
	draft_version: int
	status: str
	review_required: bool
	source: TranscriptSourceRef
	created_by: str
	created_at: datetime
	# True = 同一个 idempotency_key 的重试，返回的是第一次创建的结果，没有新建
	is_replay: bool

	def __post_init__(self) -> None:
		# 护栏 G1：创建结果只能是待审核的 Draft
		if self.status != DRAFT_STATUS or self.review_required is not True:
			raise ValueError("创建结果只能是 status=draft、review_required=true")
		require_int_at_least(self.draft_version, "draft_version", FIRST_DRAFT_VERSION)
		if self.created_at.tzinfo is None:
			raise ValueError("created_at 必须带时区")


# ---- 转换成 JSON 可表示的数据 ----

JsonValue = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]


def to_json_data(value: object) -> JsonValue:
	"""dataclass → dict，元组 → 列表，日期时间 → ISO 8601 字符串，枚举 → 取值。不认识的类型直接报错。"""
	if value is None or isinstance(value, (bool, int, float, str)):
		return value
	if isinstance(value, Enum):
		return to_json_data(value.value)
	if isinstance(value, (datetime, date)):
		return value.isoformat()
	if is_dataclass(value) and not isinstance(value, type):
		return {item.name: to_json_data(getattr(value, item.name)) for item in fields(value)}
	if isinstance(value, (tuple, list)):
		return [to_json_data(item) for item in value]
	if isinstance(value, Mapping):
		return {str(key): to_json_data(item) for key, item in value.items()}
	raise TypeError(f"无法转换成 JSON：{type(value).__name__}")


def success_response(request_id: str, result: object) -> dict[str, JsonValue]:
	"""request_id 由调用入口生成，只用于追踪这一次调用，不表示权限。"""
	return {"request_id": require_id(request_id, "request_id"), "ok": True, "result": to_json_data(result)}


def error_response(request_id: str, error: ContractError) -> dict[str, JsonValue]:
	return {"request_id": require_id(request_id, "request_id"), "ok": False, "error": to_json_data(error.to_public_dict())}
