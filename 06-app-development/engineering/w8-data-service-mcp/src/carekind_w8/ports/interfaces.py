"""W8 第 05 步：业务程序（后续的 service）依赖的数据访问接口。

接口只规定"能做什么操作、接收什么、返回什么"，不知道数据存在 JSON、SQLite、W7 索引还是别的系统。
- 本步只有测试用的内存 fake（tests/fakes/）实现这些接口；
- 读 JSON / SQLite 的真实 adapter 在第 06 步，W7 bridge 在第 07 步。

所有读取接口共用的语义：
- 单个对象不存在、或不在给定的 AccessScope 里：都返回 None，调用方分不出是哪一种；
- 列表没有可见记录：返回空 tuple，不是错误；
- 存储、文件、数据库或检索出故障：抛 DataAccessError，不能返回 None 或空 tuple 冒充"没有记录"。
数据范围只经 AccessScope / policy_role 传入，由可信上层算好；接口不接收调用者自己提交的 role 或 organisation_id。
角色能否执行操作、转录是否已确认、版本是否可用、Draft 正文怎么写，都是 service 的检查，不在接口里实现。
"""

from datetime import datetime
from types import TracebackType
from typing import Protocol

from carekind_w8.domain.models import PolicySearchResult, SearchPolicyInput
from carekind_w8.ports.records import (
	AccessScope,
	AuditEvent,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyRecord,
	IdempotencyScope,
	PersonnelFacts,
	ResidentRecord,
	ShiftRecord,
	TaskRecord,
	TranscriptRecord,
)


class PersonnelSource(Protocol):
	"""第 08 步：给可信入口建立身份用。一次返回同一份快照里的人员、班次分配、班次和住户。

	只在启动或身份建立时由可信入口调用，业务请求不能调用它，也不能传入 principal_id 以外的身份信息。
	读取失败抛 DataAccessError；入口因此失败，不给默认权限。
	"""

	def load_personnel(self) -> PersonnelFacts:
		...


class ResidentRepository(Protocol):
	"""用于 getResidentContext，以及创建 Draft 前重新读取住户。"""

	def get_resident(self, resident_id: str, scope: AccessScope) -> ResidentRecord | None:
		"""范围内返回记录；不存在或不在范围内返回 None。"""
		...


class TaskRepository(Protocol):
	"""用于 getShiftTasks，以及创建 Draft 前重新读取任务。"""

	def get_shift(self, shift_id: str, scope: AccessScope) -> ShiftRecord | None:
		"""范围内返回班次；不存在或不在范围内返回 None。service 用它区分"看不到这个班次"和"班次里没有任务"。"""
		...

	def list_tasks_for_shift(self, shift_id: str, scope: AccessScope) -> tuple[TaskRecord, ...]:
		"""这个班次里范围内的任务，按 task_id 排序；班次看不到或没有任务都返回空 tuple。"""
		...

	def get_task(self, task_id: str, scope: AccessScope) -> TaskRecord | None:
		...


class TranscriptRepository(Protocol):
	"""用于创建 Draft 前重新读取转录的版本和确认记录。"""

	def get_transcript(self, transcript_id: str, scope: AccessScope) -> TranscriptRecord | None:
		"""转录所属的任务在范围内才返回；全部版本和确认记录原样返回，不替调用方判断"是否已确认"。"""
		...


class PolicySearchPort(Protocol):
	"""用于 searchPolicy。第 07 步由 W7 bridge 实现；本步只有返回准备好结果的 fake。"""

	def search(self, query: SearchPolicyInput, policy_role: str) -> PolicySearchResult:
		"""policy_role 由 service 从可信身份映射，不来自请求。

		返回值必须：回显 policy_role、as_of、top_k；hits 不超过 top_k，rank 从 1 连续递增；
		保留每个片段的完整来源和生效日期状态，未验证的生效日期写进 unverified；
		没有匹配时 hits 为空、no_match_reason 有说明（正常结果）；检索依赖故障抛 DataAccessError。
		"""
		...


class DraftUnitOfWork(Protocol):
	"""创建一份 Draft 的原子写入边界：Draft、初始版本、幂等记录、成功审计要么一起提交，要么都不生效。

	用法：with store.begin() as unit: ...; unit.commit()。
	没有调用 commit 就离开 with，或中途抛出异常，暂存的写入全部丢弃。
	"""

	def __enter__(self) -> "DraftUnitOfWork":
		...

	def __exit__(
		self,
		exc_type: type[BaseException] | None,
		exc_value: BaseException | None,
		traceback: TracebackType | None,
	) -> None:
		...

	def find_idempotency_record(self, scope: IdempotencyScope) -> IdempotencyRecord | None:
		"""只在同一个作用域（机构 + 主体 + 用例 + key）里查；查询失败抛 DataAccessError，不返回 None。"""
		...

	def next_draft_id(self) -> str:
		"""分配新的 Draft ID。回滚后这个 ID 也不再使用。"""
		...

	def add_draft(self, draft: DraftRecord) -> None:
		...

	def add_draft_version(self, version: DraftVersionRecord) -> None:
		...

	def add_idempotency_record(self, record: IdempotencyRecord) -> None:
		...

	def add_success_audit(self, event: AuditEvent) -> None:
		"""只接受 outcome=allowed 的事件。拒绝和失败的审计走 AuditPort，与这个事务分开。"""
		...

	def commit(self) -> None:
		"""全部提交。每份暂存的 Draft 都必须有对应的当前版本；同一幂等作用域已有记录时抛 IdempotencyKeyTaken。
		任何失败都让本次暂存的写入全部不生效。"""
		...

	def rollback(self) -> None:
		...


class DraftStore(Protocol):
	def begin(self) -> DraftUnitOfWork:
		...


class AuditPort(Protocol):
	"""独立于 Draft 事务的审计：记录读取的允许、业务拒绝和失败。写入失败抛 DataAccessError，不能静默忽略。"""

	def record(self, event: AuditEvent) -> None:
		...


class Clock(Protocol):
	"""提供"现在"。测试用固定时间，结果每次一样。"""

	def now(self) -> datetime:
		"""必须带时区。"""
		...
