"""第 05 步：读取接口的内存 fake，只供测试和课堂演示，不接入任何正式运行入口。

- 数据全部通过构造参数传入，不读取 fixtures 文件，不写文件，不连 SQLite，不调用 W7 或模型；
- 构造时把传入的序列复制成自己的字典：调用者事后改自己的列表，不影响 fake；
- 返回的记录是 frozen dataclass、集合字段是 tuple：调用者改不了返回值，也就改不了存储；
- unavailable=True 模拟存储故障：每次调用都抛 DataAccessError，而不是假装"没有记录"。
"""

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime

from carekind_w8.domain.models import POLICY_ROLE_BY_PRINCIPAL_ROLE, PolicyHit, PolicyIndexRef, PolicySearchResult, SearchPolicyInput
from carekind_w8.ports.records import (
	AccessScope,
	DataAccessError,
	ResidentRecord,
	ShiftRecord,
	TaskRecord,
	TranscriptRecord,
	no_match_reason,
	unverified_effective_date_notes,
)

INJECTED_FAILURE: str = "注入的故障：存储不可用"


def index_by_id[Record](records: Iterable[Record], id_of: str) -> dict[str, Record]:
	indexed: dict[str, Record] = {}
	for record in records:
		record_id = getattr(record, id_of)
		if record_id in indexed:
			raise ValueError(f"重复的 {id_of}：{record_id}")
		indexed[record_id] = record
	return indexed


class FailureSwitch:
	"""unavailable=True 时，每个操作都先抛 DataAccessError。"""

	def __init__(self, unavailable: bool) -> None:
		self.unavailable: bool = unavailable

	def check(self, operation: str) -> None:
		if self.unavailable:
			raise DataAccessError(operation, INJECTED_FAILURE)


class InMemoryResidentRepository:
	def __init__(self, residents: Iterable[ResidentRecord], *, unavailable: bool = False) -> None:
		self._residents: dict[str, ResidentRecord] = index_by_id(residents, "resident_id")
		self._failure: FailureSwitch = FailureSwitch(unavailable)

	def get_resident(self, resident_id: str, scope: AccessScope) -> ResidentRecord | None:
		self._failure.check("get_resident")
		resident = self._residents.get(resident_id)
		if resident is None or not scope.includes_resident(resident):
			return None
		return resident


class InMemoryTaskRepository:
	def __init__(self, shifts: Iterable[ShiftRecord], tasks: Iterable[TaskRecord], *, unavailable: bool = False) -> None:
		self._shifts: dict[str, ShiftRecord] = index_by_id(shifts, "shift_id")
		self._tasks: dict[str, TaskRecord] = index_by_id(tasks, "task_id")
		self._failure: FailureSwitch = FailureSwitch(unavailable)

	def get_shift(self, shift_id: str, scope: AccessScope) -> ShiftRecord | None:
		self._failure.check("get_shift")
		shift = self._shifts.get(shift_id)
		if shift is None or not scope.includes_shift(shift):
			return None
		return shift

	def list_tasks_for_shift(self, shift_id: str, scope: AccessScope) -> tuple[TaskRecord, ...]:
		self._failure.check("list_tasks_for_shift")
		visible = [task for task in self._tasks.values() if task.shift_id == shift_id and scope.includes_task(task)]
		return tuple(sorted(visible, key=lambda task: task.task_id))

	def get_task(self, task_id: str, scope: AccessScope) -> TaskRecord | None:
		self._failure.check("get_task")
		task = self._tasks.get(task_id)
		if task is None or not scope.includes_task(task):
			return None
		return task


class InMemoryTranscriptRepository:
	"""转录本身没有分配信息：要靠它所属的任务判断是否在范围内，所以构造时也要传入任务。"""

	def __init__(
		self, tasks: Iterable[TaskRecord], transcripts: Iterable[TranscriptRecord], *, unavailable: bool = False,
	) -> None:
		self._tasks: dict[str, TaskRecord] = index_by_id(tasks, "task_id")
		self._transcripts: dict[str, TranscriptRecord] = index_by_id(transcripts, "transcript_id")
		self._failure: FailureSwitch = FailureSwitch(unavailable)

	def get_transcript(self, transcript_id: str, scope: AccessScope) -> TranscriptRecord | None:
		self._failure.check("get_transcript")
		transcript = self._transcripts.get(transcript_id)
		if transcript is None or transcript.organisation_id != scope.organisation_id:
			return None
		task = self._tasks.get(transcript.task_id)
		if task is None or task.resident_id != transcript.resident_id or not scope.includes_task(task):
			return None
		return transcript


class PreparedPolicySearch:
	"""返回事先准备好的片段：按 (policy_role, question) 原样查表，再按 top_k 截断。

	这不是 embedding 或语义检索：问题换一个字就查不到；as_of 只回显，不参与筛选。
	"""

	def __init__(
		self,
		prepared: Mapping[tuple[str, str], Sequence[PolicyHit]],
		index: PolicyIndexRef,
		*,
		unavailable: bool = False,
	) -> None:
		self._prepared: dict[tuple[str, str], tuple[PolicyHit, ...]] = {key: tuple(hits) for key, hits in prepared.items()}
		self._index: PolicyIndexRef = index
		self._failure: FailureSwitch = FailureSwitch(unavailable)

	def search(self, query: SearchPolicyInput, policy_role: str) -> PolicySearchResult:
		self._failure.check("search")
		if policy_role not in POLICY_ROLE_BY_PRINCIPAL_ROLE.values():
			raise ValueError("policy_role 必须由可信身份映射得到")
		hits = self._prepared.get((policy_role, query.question), ())[: query.top_k]
		return PolicySearchResult(
			policy_role=policy_role,
			as_of=query.as_of,
			top_k=query.top_k,
			hits=hits,
			index=self._index,
			no_match_reason=None if hits else no_match_reason(policy_role, query.as_of),
			unverified=unverified_effective_date_notes(hits, query.as_of),
		)


class FixedClock:
	def __init__(self, fixed_now: datetime) -> None:
		if fixed_now.tzinfo is None:
			raise ValueError("固定时间必须带时区")
		self._fixed_now: datetime = fixed_now

	def now(self) -> datetime:
		return self._fixed_now
