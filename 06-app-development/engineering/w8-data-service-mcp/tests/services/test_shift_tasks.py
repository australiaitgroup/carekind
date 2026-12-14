"""getShiftTasks：同一班次不同员工、不可见班次 vs 空列表、别人的任务不混入、故障不冒充空列表。"""

import unittest

from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import ShiftTasks, to_json_data
from carekind_w8.ports.records import AccessScope, TaskRecord
from tests.access.support import TASK_FOR_OTHER_STAFF, identity, tasks
from tests.contracts.seed import SHIFTS, TASKS
from tests.fakes.memory_reading import InMemoryTaskRepository
from tests.services.support import audit_rows, build_services, no_business_writes


def read(services: object, principal_id: str, shift_id: str = "SHIFT-A-AM") -> ShiftTasks:
	return services.tasks.get_shift_tasks(identity(principal_id), "REQ-T-0001", {"shift_id": shift_id})


class LeakyTaskRepository(InMemoryTaskRepository):
	"""故意坏掉的实现：不按范围过滤，把班次里所有任务都交出来。"""

	def list_tasks_for_shift(self, shift_id: str, scope: AccessScope) -> tuple[TaskRecord, ...]:
		return tuple(task for task in TASKS if task.shift_id == shift_id)


class ShiftTasksTest(unittest.TestCase):
	def test_same_shift_different_staff(self) -> None:
		services = build_services()
		a1 = read(services, "STAFF-A1")
		a2 = read(services, "STAFF-A2")
		self.assertEqual([task.task_id for task in a1.tasks], ["TASK-A01", "TASK-A02"])
		self.assertEqual([task.task_id for task in a2.tasks], ["TASK-A03"])
		self.assertEqual(audit_rows(services)[0], ("REQ-T-0001", "allowed", None, ("SHIFT-A-AM", "TASK-A01", "TASK-A02")))

	def test_result_matches_contract_format(self) -> None:
		data = to_json_data(read(build_services(), "STAFF-A1"))
		self.assertEqual(list(data), ["shift_id", "shift_name", "starts_at", "ends_at", "tasks"])
		self.assertEqual(data["starts_at"], "2026-12-11T07:00:00+11:00")
		self.assertEqual(list(data["tasks"][0]), ["task_id", "resident_id", "title", "details"])
		self.assertNotIn("assigned_staff_id", str(data))

	def test_invisible_shift_is_unavailable(self) -> None:
		for principal_id, shift_id in (("STAFF-A1", "SHIFT-B-AM"), ("STAFF-A1", "SHIFT-Z-PM"), ("STAFF-B1", "SHIFT-A-AM")):
			with self.subTest(principal=principal_id, shift=shift_id):
				services = build_services()
				with self.assertRaises(ContractError) as caught:
					read(services, principal_id, shift_id)
				self.assertEqual((caught.exception.code, caught.exception.field), (ErrorCode.RESOURCE_UNAVAILABLE, "shift_id"))
				self.assertEqual(audit_rows(services)[0][1:3], ("denied", "RESOURCE_UNAVAILABLE"))
				self.assertTrue(no_business_writes(services))

	def test_visible_shift_without_tasks_is_empty_success(self) -> None:
		services = build_services(task_repo=InMemoryTaskRepository(SHIFTS, ()))
		result = read(services, "STAFF-A1")
		self.assertEqual((result.shift_id, result.tasks), ("SHIFT-A-AM", ()))
		self.assertEqual(audit_rows(services), [("REQ-T-0001", "allowed", None, ("SHIFT-A-AM",))])

	def test_other_staff_task_never_appears(self) -> None:
		result = read(build_services(task_repo=tasks(extra=(TASK_FOR_OTHER_STAFF,))), "STAFF-A1")
		self.assertNotIn(TASK_FOR_OTHER_STAFF.task_id, [task.task_id for task in result.tasks])

	def test_leaky_repository_fails_closed(self) -> None:
		services = build_services(task_repo=LeakyTaskRepository(SHIFTS, TASKS))
		with self.assertRaises(ContractError) as caught:
			read(services, "STAFF-A1")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(audit_rows(services)[0][1], "failed")

	def test_storage_fault_is_not_an_empty_list(self) -> None:
		services = build_services(task_repo=InMemoryTaskRepository(SHIFTS, TASKS, unavailable=True))
		with self.assertRaises(ContractError) as caught:
			read(services, "STAFF-A1")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(audit_rows(services), [("REQ-T-0001", "failed", "DEPENDENCY_UNAVAILABLE", ("SHIFT-A-AM",))])

	def test_family_cannot_read_tasks(self) -> None:
		services = build_services()
		with self.assertRaises(ContractError) as caught:
			read(services, "FAMILY-A01")
		self.assertIs(caught.exception.code, ErrorCode.ACCESS_DENIED)


if __name__ == "__main__":
	unittest.main()
