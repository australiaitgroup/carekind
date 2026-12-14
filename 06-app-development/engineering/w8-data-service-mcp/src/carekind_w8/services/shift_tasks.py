"""getShiftTasks：员工读取自己在一个班次里的任务（第 04 步 contracts.md §4）。"""

from carekind_w8.access.audit import AuditRecorder, run_audited
from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.access.permissions import USE_CASE_TASKS, data_scope_for, require_visible
from carekind_w8.domain.models import ShiftTask, ShiftTasks, parse_get_shift_tasks_input
from carekind_w8.ports.interfaces import TaskRepository
from carekind_w8.ports.records import AccessScope, DataAccessError, ShiftRecord, TaskRecord


def check_tasks_in_scope(tasks: tuple[TaskRecord, ...], shift_id: str, scope: AccessScope) -> None:
	"""为什么再查一遍：repository 已按范围过滤，但这里是"别人的任务不能混进结果"的最后一道门。
	一旦 repository 交来范围外的任务，就当作数据层故障（failed，DEPENDENCY_UNAVAILABLE），不悄悄过滤掉。"""
	for task in tasks:
		if task.shift_id != shift_id or not scope.includes_task(task):
			raise DataAccessError("list_tasks_for_shift", "返回了不属于本班次或不在范围内的任务")


def to_shift_tasks(shift: ShiftRecord, tasks: tuple[TaskRecord, ...]) -> ShiftTasks:
	"""不返回 assigned_staff_id、organisation_id：范围内的任务都属于当前操作人。顺序沿用 repository（按 task_id）。"""
	return ShiftTasks(shift.shift_id, shift.name, shift.starts_at, shift.ends_at,
		tuple(ShiftTask(task.task_id, task.resident_id, task.title, task.details) for task in tasks))


class ShiftTasksService:
	def __init__(self, tasks: TaskRepository, audit: AuditRecorder) -> None:
		self._tasks: TaskRepository = tasks
		self._audit: AuditRecorder = audit

	def get_shift_tasks(self, identity: TrustedIdentity, request_id: str, request: object) -> ShiftTasks:
		"""先确认班次可见（看不到 → RESOURCE_UNAVAILABLE），再取本人的任务（没有任务 → 成功的空 tasks）。
		不加"班次必须是今天"之类的日期规则：契约没有规定，固定日期的教学样本也要能查询。"""
		def operation(audited_ids: list[str]) -> ShiftTasks:
			query = parse_get_shift_tasks_input(request)
			audited_ids.append(query.shift_id)
			scope = data_scope_for(identity, USE_CASE_TASKS)
			shift = require_visible(self._tasks.get_shift(query.shift_id, scope), "shift_id")
			tasks = self._tasks.list_tasks_for_shift(query.shift_id, scope)
			check_tasks_in_scope(tasks, query.shift_id, scope)
			audited_ids.extend(task.task_id for task in tasks)
			return to_shift_tasks(shift, tasks)

		return run_audited(self._audit, identity, USE_CASE_TASKS, request_id, operation)
