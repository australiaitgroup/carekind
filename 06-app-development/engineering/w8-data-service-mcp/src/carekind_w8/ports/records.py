"""W8 第 05 步：数据访问接口（port）使用的数据类型，与存储方式无关。

和第 04 步 domain 里"用例输入输出"的区别：
- 用例输出（例如 ResidentContext）是 service 对外返回的样子，只含这个功能需要的字段；
- 这里的记录（例如 ResidentRecord）表示"存储里有什么"，含 organisation_id、assigned_staff_id 等内部字段，
  只在 service 内部使用，不直接返回给调用者。
它们都不是 JSON 字典或数据库行：port 的实现负责把文件或数据库里的数据转成这些类型，service 拿不到原始字典或连接。
能复用的 domain 类型直接复用：ShiftAssignmentScope、TranscriptSourceRef、ProgressNoteDraftCreated、PolicyHit、ErrorCode。
记录都是 frozen dataclass，集合字段只接受 tuple：调用者拿到返回值后改不了它，也就改不了存储。
本模块只用标准库和 carekind_w8.domain，不导入 MCP SDK、sqlite3、JSON 读取代码或 W7。
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from carekind_w8.domain.errors import ErrorCode
from carekind_w8.domain.models import (
	DRAFT_STATUS,
	FIRST_DRAFT_VERSION,
	PolicyHit,
	ProgressNoteDraftCreated,
	ShiftAssignmentScope,
	TranscriptSourceRef,
)

UseCase = Literal["getResidentContext", "getShiftTasks", "searchPolicy", "createProgressNoteDraft"]
USE_CASES: tuple[str, ...] = ("getResidentContext", "getShiftTasks", "searchPolicy", "createProgressNoteDraft")
USE_CASE_CREATE_DRAFT: str = "createProgressNoteDraft"


def require_tuple(value: object, field_name: str) -> None:
	# 列表可以被调用者事后修改；只收 tuple，记录才真正不可变
	if not isinstance(value, tuple):
		raise TypeError(f"{field_name} 必须是 tuple")


def require_aware(value: object, field_name: str) -> None:
	if not isinstance(value, datetime) or value.tzinfo is None:
		raise ValueError(f"{field_name} 必须是带时区的时间")


# ---- 数据范围：由可信上层（service）算好后传入 ----

@dataclass(frozen=True)
class AccessScope:
	"""service 根据可信 Principal 算出的数据范围。repository 只按它过滤，不看角色，也不读请求参数。

	第 05 步在测试里直接构造它；第 08 步起由 carekind_w8.access.identity 从 principals.json 和 shifts.json 的分配算出。
	"""

	organisation_id: str
	# 任务按"分配给谁"过滤
	principal_id: str
	# 复用第 04 步的 ShiftAssignmentScope：在哪个班次负责哪些住户
	assignments: tuple[ShiftAssignmentScope, ...]

	def __post_init__(self) -> None:
		require_tuple(self.assignments, "assignments")

	def shift_ids(self) -> frozenset[str]:
		return frozenset(assignment.shift_id for assignment in self.assignments)

	def resident_ids(self) -> frozenset[str]:
		return frozenset(resident_id for assignment in self.assignments for resident_id in assignment.resident_ids)

	# 下面三条是"在范围内"的唯一定义；每条都先比对机构，范围里误写了别的机构的 ID 也取不回来
	def includes_resident(self, resident: "ResidentRecord") -> bool:
		return resident.organisation_id == self.organisation_id and resident.resident_id in self.resident_ids()

	def includes_shift(self, shift: "ShiftRecord") -> bool:
		return shift.organisation_id == self.organisation_id and shift.shift_id in self.shift_ids()

	def includes_task(self, task: "TaskRecord") -> bool:
		if task.organisation_id != self.organisation_id or task.assigned_staff_id != self.principal_id:
			return False
		return any(
			assignment.shift_id == task.shift_id and task.resident_id in assignment.resident_ids
			for assignment in self.assignments
		)


# ---- 建立可信身份用的人员资料（第 08 步）：字段名与第 03 步 fixtures 相同 ----

@dataclass(frozen=True)
class PrincipalRecord:
	"""principals.json 里的一条人员资料。只给可信入口建立身份用，不是请求参数，也不直接返回给调用者。"""

	principal_id: str
	display_name: str
	role: str
	organisation_id: str
	# staff 才有；family 为空
	assigned_shift_ids: tuple[str, ...]
	# family 才有；staff 为空。本课不授予任何读取权限
	related_resident_ids: tuple[str, ...]

	def __post_init__(self) -> None:
		require_tuple(self.assigned_shift_ids, "assigned_shift_ids")
		require_tuple(self.related_resident_ids, "related_resident_ids")


@dataclass(frozen=True)
class ShiftAssignmentRecord:
	"""shifts.json 某个班次 assignments 里的一条：这名员工在这个班次负责哪些住户。"""

	shift_id: str
	staff_id: str
	resident_ids: tuple[str, ...]

	def __post_init__(self) -> None:
		require_tuple(self.resident_ids, "resident_ids")


@dataclass(frozen=True)
class PersonnelFacts:
	"""建立可信身份要用的全部事实。必须来自同一份数据快照：人员、班次分配、班次和住户不能分几次读。"""

	# 数据来源的编号，例如第 06 步 JSON 快照的 snapshot_id
	source_id: str
	principals: Mapping[str, "PrincipalRecord"]
	shifts: Mapping[str, "ShiftRecord"]
	residents: Mapping[str, "ResidentRecord"]
	shift_assignments: tuple["ShiftAssignmentRecord", ...]

	def __post_init__(self) -> None:
		require_tuple(self.shift_assignments, "shift_assignments")


# ---- 读取用的记录：字段名与第 03 步 fixtures 相同 ----

@dataclass(frozen=True)
class ResidentRecord:
	resident_id: str
	organisation_id: str
	display_name: str
	room: str
	daily_preferences: tuple[str, ...]

	def __post_init__(self) -> None:
		require_tuple(self.daily_preferences, "daily_preferences")


@dataclass(frozen=True)
class ShiftRecord:
	"""班次本身。员工分配不在这里：它属于可信身份，经 AccessScope 传入。"""

	shift_id: str
	organisation_id: str
	name: str
	starts_at: datetime
	ends_at: datetime

	def __post_init__(self) -> None:
		require_aware(self.starts_at, "starts_at")
		require_aware(self.ends_at, "ends_at")


@dataclass(frozen=True)
class TaskRecord:
	task_id: str
	organisation_id: str
	shift_id: str
	resident_id: str
	assigned_staff_id: str
	title: str
	details: str


@dataclass(frozen=True)
class TranscriptVersion:
	version: int
	text: str
	created_by: str
	created_at: datetime
	note: str

	def __post_init__(self) -> None:
		require_aware(self.created_at, "created_at")


@dataclass(frozen=True)
class TranscriptConfirmation:
	"""针对某一个版本的人工确认。"""

	version: int
	confirmed_by: str
	confirmed_at: datetime

	def __post_init__(self) -> None:
		require_aware(self.confirmed_at, "confirmed_at")


@dataclass(frozen=True)
class TranscriptRecord:
	"""全部版本和全部确认记录原样保留。当前版本是否已确认，由后续 service 判断，不在这里算。"""

	transcript_id: str
	organisation_id: str
	task_id: str
	resident_id: str
	current_version: int
	versions: tuple[TranscriptVersion, ...]
	confirmations: tuple[TranscriptConfirmation, ...]

	def __post_init__(self) -> None:
		require_tuple(self.versions, "versions")
		require_tuple(self.confirmations, "confirmations")
		known_versions = {item.version for item in self.versions}
		if self.current_version not in known_versions:
			raise ValueError("current_version 必须是已有的版本")
		if any(item.version not in known_versions for item in self.confirmations):
			raise ValueError("确认记录必须指向已有的版本")


# ---- 政策检索：输出复用第 04 步的 PolicySearchResult；这两句说明的写法所有实现共用 ----

def unverified_effective_date_notes(hits: tuple[PolicyHit, ...], as_of: date) -> tuple[str, ...]:
	return tuple(
		f"{hit.source.chunk_id}：原文未声明 effective_date，无法确认在 {as_of.isoformat()} 是否已生效；按 status=current 和权限参与检索"
		for hit in hits
		if not hit.effective_date_verified
	)


def no_match_reason(policy_role: str, as_of: date) -> str:
	return f"没有角色 {policy_role} 可读、status 为 current 且在 {as_of.isoformat()} 已生效的片段"


# ---- 写入用的记录：Draft、幂等、审计 ----

@dataclass(frozen=True)
class DraftRecord:
	draft_id: str
	organisation_id: str
	source: TranscriptSourceRef
	status: str
	review_required: bool
	current_version: int
	created_by: str
	created_at: datetime

	def __post_init__(self) -> None:
		# 护栏 G1：存储里的 Draft 也只能是待审核
		if self.status != DRAFT_STATUS or self.review_required is not True:
			raise ValueError("Draft 只能是 status=draft、review_required=true")
		if self.current_version < FIRST_DRAFT_VERSION:
			raise ValueError("current_version 必须 >= 1")
		require_aware(self.created_at, "created_at")


@dataclass(frozen=True)
class DraftVersionRecord:
	"""Draft 某一版的正文。正文怎么组装由后续 service 决定，这里只保存。"""

	draft_id: str
	draft_version: int
	body: str
	created_by: str
	created_at: datetime

	def __post_init__(self) -> None:
		if self.draft_version < FIRST_DRAFT_VERSION:
			raise ValueError("draft_version 必须 >= 1")
		require_aware(self.created_at, "created_at")


@dataclass(frozen=True)
class IdempotencyScope:
	"""幂等记录的作用域：机构 + 可信主体 + 用例 + key。不同人用同一个 key 互不影响。"""

	organisation_id: str
	principal_id: str
	use_case: UseCase
	idempotency_key: str


@dataclass(frozen=True)
class IdempotencyRecord:
	"""第一次成功创建时保存：请求指纹和当时的结果。重试时 service 比对指纹，相同就返回这份结果。"""

	scope: IdempotencyScope
	# 第 04 步 CreateProgressNoteDraftInput.request_fingerprint() 的值
	request_fingerprint: str
	result: ProgressNoteDraftCreated

	def __post_init__(self) -> None:
		if self.result.is_replay:
			raise ValueError("保存的是第一次的结果，is_replay 必须是 false")


AuditOutcome = Literal["allowed", "denied", "failed"]
AUDIT_OUTCOMES: tuple[str, ...] = ("allowed", "denied", "failed")


@dataclass(frozen=True)
class AuditEvent:
	"""一次操作的审计事件。只记 ID、用例和结果，不记转录正文、住户资料、SQL 或 stacktrace。"""

	request_id: str
	occurred_at: datetime
	organisation_id: str
	principal_id: str
	use_case: UseCase
	outcome: AuditOutcome
	# allowed 时为空；denied / failed 时必须写错误代码
	error_code: ErrorCode | None
	resource_ids: tuple[str, ...]

	def __post_init__(self) -> None:
		require_aware(self.occurred_at, "occurred_at")
		require_tuple(self.resource_ids, "resource_ids")
		if self.outcome not in AUDIT_OUTCOMES:
			raise ValueError(f"outcome 必须是 {' / '.join(AUDIT_OUTCOMES)} 之一")
		if (self.outcome == "allowed") != (self.error_code is None):
			raise ValueError("allowed 不带 error_code；denied / failed 必须带 error_code")


# ---- port 的异常 ----

class DataAccessError(Exception):
	"""读写存储或调用检索失败。和"没有记录"（返回 None 或空元组）是两回事，不能互相伪装。

	只带操作名和原因类别，不带 SQL、文件内容、转录正文或 stacktrace。后续 service 把它转成 DEPENDENCY_UNAVAILABLE。
	"""

	def __init__(self, operation: str, cause_category: str) -> None:
		super().__init__(f"{operation}：{cause_category}")
		self.operation: str = operation
		self.cause_category: str = cause_category


class IdempotencyKeyTaken(Exception):
	"""提交时发现同一个幂等作用域已有记录（例如另一个请求先提交了）。这次提交整体不生效。"""

	def __init__(self, scope: IdempotencyScope) -> None:
		super().__init__("同一作用域的 idempotency_key 已有记录，本次提交没有生效")
		self.scope: IdempotencyScope = scope
