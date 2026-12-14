"""第 05 步：读取接口的共用契约测试。

每个类是 mixin（不继承 TestCase，自己不会被 unittest 收集）。具体实现的测试类同时继承 mixin 和 unittest.TestCase，
并实现 build_* 工厂方法：把与存储无关的种子记录放进自己的存储，返回接口实现。
- 内存 fake：直接把记录传给构造参数（tests/contracts/test_memory_fakes.py）；
- 第 06 步的 JSON / SQLite adapter：把同样的记录写进临时文件或临时数据库，再复用这里全部适用的断言。
unavailable=True 时工厂要返回一个底层存储出故障的实现（fake 注入故障；真实 adapter 可以给一个读不了的文件或已关闭的连接）。
断言只看行为和最终数据，不检查内部调用了哪个方法、调用了几次。
"""

import dataclasses
import unittest
from collections.abc import Sequence
from datetime import date

from carekind_w8.domain.models import (
	RELEVANCE_NOTE,
	PolicyHit,
	PolicyIndexRef,
	PolicySearchResult,
	SearchPolicyInput,
	ShiftAssignmentScope,
)
from carekind_w8.ports.interfaces import PolicySearchPort, ResidentRepository, TaskRepository, TranscriptRepository
from carekind_w8.ports.records import (
	AccessScope,
	DataAccessError,
	ResidentRecord,
	ShiftRecord,
	TaskRecord,
	TranscriptRecord,
)
from tests.contracts import seed


def by_id[Record](records: Sequence[Record], id_of: str, wanted: str) -> Record:
	return next(record for record in records if getattr(record, id_of) == wanted)


class ResidentRepositoryContract:
	def build_resident_repository(
		self, residents: Sequence[ResidentRecord], *, unavailable: bool = False,
	) -> ResidentRepository:
		raise NotImplementedError

	def test_reads_resident_in_scope(self) -> None:
		repository = self.build_resident_repository(seed.RESIDENTS)
		resident = repository.get_resident("RES-A01", seed.SCOPE_STAFF_A1)
		self.assertIsInstance(resident, ResidentRecord)
		self.assertEqual(resident, by_id(seed.RESIDENTS, "resident_id", "RES-A01"))
		self.assertEqual(resident.daily_preferences, ("早餐喜欢配一杯温水", "上午喜欢去活动室听音乐"))

	def test_out_of_scope_and_unknown_look_the_same(self) -> None:
		repository = self.build_resident_repository(seed.RESIDENTS)
		# 同机构但未分配、别的机构、不存在：都是 None，调用方分不出来
		self.assertIsNone(repository.get_resident("RES-A03", seed.SCOPE_STAFF_A1))
		self.assertIsNone(repository.get_resident("RES-B01", seed.SCOPE_STAFF_A1))
		self.assertIsNone(repository.get_resident("RES-A99", seed.SCOPE_STAFF_A1))
		self.assertIsNone(repository.get_resident("RES-A01", seed.SCOPE_STAFF_B1))

	def test_other_organisation_is_not_returned_even_if_scope_lists_its_id(self) -> None:
		repository = self.build_resident_repository(seed.RESIDENTS)
		# 范围里误写了 ORG-B 的住户 ID：机构不同，仍然取不回来
		wrong_scope = AccessScope("ORG-A", "STAFF-A1", (ShiftAssignmentScope("SHIFT-A-AM", ("RES-A01", "RES-B01")),))
		self.assertIsNone(repository.get_resident("RES-B01", wrong_scope))
		self.assertIsNotNone(repository.get_resident("RES-A01", wrong_scope))

	def test_empty_scope_sees_nothing(self) -> None:
		repository = self.build_resident_repository(seed.RESIDENTS)
		self.assertIsNone(repository.get_resident("RES-A01", AccessScope("ORG-A", "STAFF-A1", ())))

	def test_storage_failure_is_not_reported_as_missing(self) -> None:
		repository = self.build_resident_repository(seed.RESIDENTS, unavailable=True)
		with self.assertRaises(DataAccessError):
			repository.get_resident("RES-A01", seed.SCOPE_STAFF_A1)

	def test_caller_changes_do_not_reach_storage(self) -> None:
		seed_list = list(seed.RESIDENTS)
		repository = self.build_resident_repository(seed_list)
		seed_list.clear()
		resident = repository.get_resident("RES-A01", seed.SCOPE_STAFF_A1)
		self.assertIsNotNone(resident, "构造后清空调用者自己的列表，不能影响存储")
		with self.assertRaises(dataclasses.FrozenInstanceError):
			resident.room = "A-999"
		with self.assertRaises(AttributeError):
			resident.daily_preferences.append("改动")
		self.assertEqual(repository.get_resident("RES-A01", seed.SCOPE_STAFF_A1).room, "A-101")


class TaskRepositoryContract:
	def build_task_repository(
		self, shifts: Sequence[ShiftRecord], tasks: Sequence[TaskRecord], *, unavailable: bool = False,
	) -> TaskRepository:
		raise NotImplementedError

	def test_reads_shift_in_scope_and_hides_others(self) -> None:
		repository = self.build_task_repository(seed.SHIFTS, seed.TASKS)
		shift = repository.get_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1)
		self.assertEqual(shift, by_id(seed.SHIFTS, "shift_id", "SHIFT-A-AM"))
		self.assertIsNotNone(shift.starts_at.tzinfo)
		self.assertIsNone(repository.get_shift("SHIFT-B-AM", seed.SCOPE_STAFF_A1))
		self.assertIsNone(repository.get_shift("SHIFT-X", seed.SCOPE_STAFF_A1))

	def test_lists_only_tasks_assigned_in_scope(self) -> None:
		repository = self.build_task_repository(seed.SHIFTS, seed.TASKS)
		# 同一个班次，结果由传入的范围决定
		a1_tasks = repository.list_tasks_for_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1)
		a2_tasks = repository.list_tasks_for_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A2)
		self.assertIsInstance(a1_tasks, tuple)
		self.assertEqual([task.task_id for task in a1_tasks], ["TASK-A01", "TASK-A02"])
		self.assertEqual([task.task_id for task in a2_tasks], ["TASK-A03"])
		self.assertEqual(a1_tasks[0], by_id(seed.TASKS, "task_id", "TASK-A01"))

	def test_no_visible_tasks_is_an_empty_tuple(self) -> None:
		repository = self.build_task_repository(seed.SHIFTS, seed.TASKS)
		self.assertEqual(repository.list_tasks_for_shift("SHIFT-B-AM", seed.SCOPE_STAFF_A1), ())
		self.assertEqual(repository.list_tasks_for_shift("SHIFT-X", seed.SCOPE_STAFF_A1), ())
		# 构造：班次可见，但存储里没有任何任务
		no_tasks = self.build_task_repository(seed.SHIFTS, ())
		self.assertIsNotNone(no_tasks.get_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1))
		self.assertEqual(no_tasks.list_tasks_for_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1), ())

	def test_get_task_uses_assignment_not_organisation(self) -> None:
		repository = self.build_task_repository(seed.SHIFTS, seed.TASKS)
		self.assertEqual(repository.get_task("TASK-A01", seed.SCOPE_STAFF_A1).resident_id, "RES-A01")
		self.assertIsNone(repository.get_task("TASK-A03", seed.SCOPE_STAFF_A1), "同机构但分配给 STAFF-A2")
		self.assertIsNone(repository.get_task("TASK-B01", seed.SCOPE_STAFF_A1))
		self.assertIsNone(repository.get_task("TASK-A99", seed.SCOPE_STAFF_A1))

	def test_task_of_another_staff_is_hidden_even_if_resident_is_shared(self) -> None:
		repository = self.build_task_repository(seed.SHIFTS, seed.TASKS)
		# 构造的范围：A1 在这个班次也负责 RES-A03。TASK-A03 仍然分配给 STAFF-A2，A1 不能看到
		shared = AccessScope("ORG-A", "STAFF-A1", (ShiftAssignmentScope("SHIFT-A-AM", ("RES-A01", "RES-A02", "RES-A03")),))
		self.assertIsNone(repository.get_task("TASK-A03", shared))
		self.assertEqual([task.task_id for task in repository.list_tasks_for_shift("SHIFT-A-AM", shared)],
			["TASK-A01", "TASK-A02"])

	def test_storage_failure_is_not_reported_as_empty(self) -> None:
		repository = self.build_task_repository(seed.SHIFTS, seed.TASKS, unavailable=True)
		for read in (
			lambda: repository.get_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1),
			lambda: repository.list_tasks_for_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1),
			lambda: repository.get_task("TASK-A01", seed.SCOPE_STAFF_A1),
		):
			with self.subTest(read=read), self.assertRaises(DataAccessError):
				read()

	def test_caller_changes_do_not_reach_storage(self) -> None:
		task_list = list(seed.TASKS)
		repository = self.build_task_repository(seed.SHIFTS, task_list)
		task_list.clear()
		tasks = repository.list_tasks_for_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1)
		with self.assertRaises(AttributeError):
			tasks.append(by_id(seed.TASKS, "task_id", "TASK-A03"))
		with self.assertRaises(dataclasses.FrozenInstanceError):
			tasks[0].title = "改动"
		self.assertEqual(
			[task.title for task in repository.list_tasks_for_shift("SHIFT-A-AM", seed.SCOPE_STAFF_A1)],
			["协助早餐", "陪同花园散步"],
		)


class TranscriptRepositoryContract:
	def build_transcript_repository(
		self, tasks: Sequence[TaskRecord], transcripts: Sequence[TranscriptRecord], *, unavailable: bool = False,
	) -> TranscriptRepository:
		raise NotImplementedError

	def test_keeps_every_version_and_confirmation(self) -> None:
		repository = self.build_transcript_repository(seed.TASKS, seed.TRANSCRIPTS)
		transcript = repository.get_transcript("TR-A03", seed.SCOPE_STAFF_A2)
		self.assertEqual(transcript, by_id(seed.TRANSCRIPTS, "transcript_id", "TR-A03"))
		self.assertEqual(transcript.current_version, 2)
		self.assertEqual([version.version for version in transcript.versions], [1, 2])
		# 只有 v1 的旧确认；repository 不能把它"套"到 v2 上，也不能丢掉它
		self.assertEqual([(item.version, item.confirmed_by) for item in transcript.confirmations], [(1, "STAFF-A2")])

	def test_unconfirmed_transcript_has_no_confirmation(self) -> None:
		repository = self.build_transcript_repository(seed.TASKS, seed.TRANSCRIPTS)
		self.assertEqual(repository.get_transcript("TR-A02", seed.SCOPE_STAFF_A1).confirmations, ())
		confirmed = repository.get_transcript("TR-A01", seed.SCOPE_STAFF_A1).confirmations
		self.assertEqual([(item.version, item.confirmed_by, item.confirmed_at) for item in confirmed],
			[(1, "STAFF-A1", seed.at(8, 45))])

	def test_transcript_of_unassigned_task_is_missing(self) -> None:
		repository = self.build_transcript_repository(seed.TASKS, seed.TRANSCRIPTS)
		self.assertIsNone(repository.get_transcript("TR-A03", seed.SCOPE_STAFF_A1))
		self.assertIsNone(repository.get_transcript("TR-A01", seed.SCOPE_STAFF_B1))
		self.assertIsNone(repository.get_transcript("TR-A99", seed.SCOPE_STAFF_A1))

	def test_storage_failure_is_not_reported_as_missing(self) -> None:
		repository = self.build_transcript_repository(seed.TASKS, seed.TRANSCRIPTS, unavailable=True)
		with self.assertRaises(DataAccessError):
			repository.get_transcript("TR-A01", seed.SCOPE_STAFF_A1)


def assert_policy_result_invariants(
	case: unittest.TestCase, result: PolicySearchResult, query: SearchPolicyInput, policy_role: str,
) -> None:
	"""任何 PolicySearchPort 实现（包括第 07 步的 W7 bridge）都应满足的形状约定。"""
	case.assertIsInstance(result, PolicySearchResult)
	case.assertEqual((result.policy_role, result.as_of, result.top_k), (policy_role, query.as_of, query.top_k))
	case.assertLessEqual(len(result.hits), query.top_k)
	case.assertEqual([hit.rank for hit in result.hits], list(range(1, len(result.hits) + 1)))
	case.assertEqual(result.no_match_reason is None, len(result.hits) > 0)
	case.assertEqual(result.relevance_note, RELEVANCE_NOTE)
	for hit in result.hits:
		if not hit.effective_date_verified:
			case.assertTrue(any(note.startswith(hit.source.chunk_id + "：") for note in result.unverified),
				f"{hit.source.chunk_id} 的未验证生效日期没有写进 unverified")


class PolicySearchContract:
	"""前三项需要能预先放入片段的实现（fake）；W7 bridge 不能预置数据，只复用 assert_policy_result_invariants 和故障项。"""

	def build_policy_search(
		self, prepared: dict[tuple[str, str], tuple[PolicyHit, ...]], index: PolicyIndexRef, *, unavailable: bool = False,
	) -> PolicySearchPort:
		raise NotImplementedError

	def test_sources_and_unverified_dates_are_kept(self) -> None:
		search = self.build_policy_search(seed.PREPARED_POLICY_HITS, seed.POLICY_INDEX)
		query = SearchPolicyInput(seed.POLICY_QUESTION, seed.POLICY_AS_OF, 3)
		result = search.search(query, "family")
		assert_policy_result_invariants(self, result, query, "family")
		self.assertEqual(result.hits, seed.FAMILY_VISITING_HITS)
		self.assertEqual(result.index, seed.POLICY_INDEX)
		self.assertEqual([hit.effective_date_verified for hit in result.hits], [False, False, False])
		self.assertEqual(len(result.unverified), 3)
		self.assertIn("2026-12-07", result.unverified[0])

	def test_top_k_limits_hits(self) -> None:
		search = self.build_policy_search(seed.PREPARED_POLICY_HITS, seed.POLICY_INDEX)
		query = SearchPolicyInput(seed.POLICY_QUESTION, seed.POLICY_AS_OF, 1)
		result = search.search(query, "family")
		assert_policy_result_invariants(self, result, query, "family")
		self.assertEqual([hit.source.chunk_id for hit in result.hits], ["visiting@2.0:sec-03:001"])

	def test_no_match_is_a_normal_empty_result(self) -> None:
		search = self.build_policy_search(seed.PREPARED_POLICY_HITS, seed.POLICY_INDEX)
		query = SearchPolicyInput("探访时可以带宠物吗？", date(2026, 12, 11), 3)
		result = search.search(query, "family")
		assert_policy_result_invariants(self, result, query, "family")
		self.assertEqual((result.hits, result.unverified), ((), ()))
		self.assertIn("family", result.no_match_reason)

	def test_dependency_failure_is_not_an_empty_result(self) -> None:
		search = self.build_policy_search(seed.PREPARED_POLICY_HITS, seed.POLICY_INDEX, unavailable=True)
		with self.assertRaises(DataAccessError):
			search.search(SearchPolicyInput(seed.POLICY_QUESTION, seed.POLICY_AS_OF, 3), "family")
