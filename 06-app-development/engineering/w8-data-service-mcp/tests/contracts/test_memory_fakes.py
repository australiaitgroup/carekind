"""第 05 步：把内存 fake 接到共用契约测试上运行。

这里只证明 fake 满足接口约定；它不读业务 JSON、不连 SQLite、不调用 W7。
第 06 步的真实 adapter 另写一个这样的文件，继承同一组 *Contract mixin，实现自己的 build_* 方法即可。
在 W8 目录运行：.venv/bin/python -m unittest discover -s tests -v
"""

import unittest
from collections.abc import Sequence
from datetime import datetime

from carekind_w8.domain.models import PolicyHit, PolicyIndexRef, SearchPolicyInput
from carekind_w8.ports.records import ResidentRecord, ShiftRecord, TaskRecord, TranscriptRecord
from tests.contracts import seed
from tests.contracts.read_contracts import (
	PolicySearchContract,
	ResidentRepositoryContract,
	TaskRepositoryContract,
	TranscriptRepositoryContract,
)
from tests.contracts.write_contracts import AuditPortContract, DraftUnitOfWorkContract, StoredWrites, WriteSide
from tests.fakes.memory_reading import (
	FixedClock,
	InMemoryResidentRepository,
	InMemoryTaskRepository,
	InMemoryTranscriptRepository,
	PreparedPolicySearch,
)
from tests.fakes.memory_writing import InMemoryDraftStore


class InMemoryResidentRepositoryTest(ResidentRepositoryContract, unittest.TestCase):
	def build_resident_repository(
		self, residents: Sequence[ResidentRecord], *, unavailable: bool = False,
	) -> InMemoryResidentRepository:
		return InMemoryResidentRepository(residents, unavailable=unavailable)


class InMemoryTaskRepositoryTest(TaskRepositoryContract, unittest.TestCase):
	def build_task_repository(
		self, shifts: Sequence[ShiftRecord], tasks: Sequence[TaskRecord], *, unavailable: bool = False,
	) -> InMemoryTaskRepository:
		return InMemoryTaskRepository(shifts, tasks, unavailable=unavailable)


class InMemoryTranscriptRepositoryTest(TranscriptRepositoryContract, unittest.TestCase):
	def build_transcript_repository(
		self, tasks: Sequence[TaskRecord], transcripts: Sequence[TranscriptRecord], *, unavailable: bool = False,
	) -> InMemoryTranscriptRepository:
		return InMemoryTranscriptRepository(tasks, transcripts, unavailable=unavailable)


class PreparedPolicySearchTest(PolicySearchContract, unittest.TestCase):
	def build_policy_search(
		self, prepared: dict[tuple[str, str], tuple[PolicyHit, ...]], index: PolicyIndexRef, *, unavailable: bool = False,
	) -> PreparedPolicySearch:
		return PreparedPolicySearch(prepared, index, unavailable=unavailable)


def memory_write_side(fail_at: str | None) -> WriteSide:
	store = InMemoryDraftStore(fail_at=fail_at)
	return WriteSide(
		drafts=store,
		audit=store,
		read_back=lambda: StoredWrites(store.drafts(), store.draft_versions(), store.idempotency_records(), store.audit_events()),
	)


class InMemoryDraftUnitOfWorkTest(DraftUnitOfWorkContract, unittest.TestCase):
	def build_write_side(self, *, fail_at: str | None = None) -> WriteSide:
		return memory_write_side(fail_at)


class InMemoryAuditPortTest(AuditPortContract, unittest.TestCase):
	def build_write_side(self, *, fail_at: str | None = None) -> WriteSide:
		return memory_write_side(fail_at)


class FakeOnlyTest(unittest.TestCase):
	"""只针对 fake 自身的检查，不属于共用契约。"""

	def test_fixed_clock_and_predictable_draft_ids(self) -> None:
		clock = FixedClock(seed.EXAMPLE_NOW)
		self.assertEqual((clock.now(), clock.now()), (seed.EXAMPLE_NOW, seed.EXAMPLE_NOW))
		with self.assertRaises(ValueError):
			FixedClock(datetime(2026, 12, 11, 16))
		with InMemoryDraftStore().begin() as unit:
			self.assertEqual((unit.next_draft_id(), unit.next_draft_id()), ("DRAFT-MEM-0001", "DRAFT-MEM-0002"))

	def test_duplicate_seed_ids_are_rejected(self) -> None:
		with self.assertRaises(ValueError):
			InMemoryResidentRepository(seed.RESIDENTS + seed.RESIDENTS[:1])

	def test_prepared_search_is_a_lookup_by_role_and_exact_question(self) -> None:
		search = PreparedPolicySearch(seed.PREPARED_POLICY_HITS, seed.POLICY_INDEX)
		family = search.search(SearchPolicyInput(seed.POLICY_QUESTION, seed.POLICY_AS_OF, 3), "family")
		staff = search.search(SearchPolicyInput(seed.POLICY_QUESTION, seed.POLICY_AS_OF, 3), "staff")
		reworded = search.search(SearchPolicyInput("家属探访要提前多久预约？", seed.POLICY_AS_OF, 3), "family")
		self.assertEqual((len(family.hits), len(staff.hits), len(reworded.hits)), (3, 0, 0))
		with self.assertRaises(ValueError):
			search.search(SearchPolicyInput(seed.POLICY_QUESTION, seed.POLICY_AS_OF, 3), "admin")

	def test_unknown_failure_point_is_rejected(self) -> None:
		with self.assertRaises(ValueError):
			InMemoryDraftStore(fail_at="somewhere")


if __name__ == "__main__":
	unittest.main()
