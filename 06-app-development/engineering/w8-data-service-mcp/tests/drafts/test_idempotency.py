"""防重复提交：同 key 同请求重放、同 key 不同内容冲突（不再读新来源）、作用域按主体隔离、两个调用同时提交同一个 key。"""

import unittest

from carekind_w8.access.audit import REPLAY_MARK
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import to_json_data
from carekind_w8.ports.records import TranscriptConfirmation, TranscriptRecord, TranscriptVersion
from tests.access.support import transcripts
from tests.contracts.seed import TASKS, TRANSCRIPTS, at
from tests.fakes.memory_reading import InMemoryTranscriptRepository
from tests.drafts.support import (
	KEY_A1,
	REQUEST_A01,
	REQUEST_A02,
	Drafts,
	HookedStore,
	audit_rows,
	build_drafts,
	business_counts,
	request_a03,
)


class CountingTranscripts:
	"""记录 get_transcript 被调用了几次：用来证明冲突时没有去读新请求的来源。"""

	def __init__(self) -> None:
		self.inner = transcripts()
		self.calls: list[str] = []

	def get_transcript(self, transcript_id: str, scope: object) -> object:
		self.calls.append(transcript_id)
		return self.inner.get_transcript(transcript_id, scope)


class ReplayTest(unittest.TestCase):
	def test_same_request_returns_first_result(self) -> None:
		drafts = build_drafts()
		first = drafts.create("STAFF-A1", REQUEST_A01, "REQ-D-0001")
		again = drafts.create("STAFF-A1", dict(REQUEST_A01), "REQ-D-0002")
		first_data, again_data = to_json_data(first), to_json_data(again)
		self.assertEqual(again_data.pop("is_replay"), True)
		self.assertEqual(first_data.pop("is_replay"), False)
		self.assertEqual(first_data, again_data)
		self.assertEqual(business_counts(drafts.store), (1, 1, 1))
		self.assertEqual(audit_rows(drafts.store)[1], ("REQ-D-0002", "allowed", None, (first.draft_id, "TR-A01", REPLAY_MARK)))

	def test_replay_does_not_reread_sources(self) -> None:
		counting = CountingTranscripts()
		drafts = build_drafts(transcript_repo=counting)
		drafts.create("STAFF-A1", REQUEST_A01)
		drafts.create("STAFF-A1", REQUEST_A01, "REQ-D-0002")
		self.assertEqual(counting.calls, ["TR-A01"])

	def test_same_key_different_content_conflicts_without_reading_new_source(self) -> None:
		counting = CountingTranscripts()
		drafts = build_drafts(transcript_repo=counting)
		drafts.create("STAFF-A1", REQUEST_A01)
		# 契约 D3：沿用 D1 的 key 换成 TR-A02（未确认）。冲突优先，不去看 TR-A02
		with self.assertRaises(ContractError) as caught:
			drafts.create("STAFF-A1", dict(REQUEST_A02, idempotency_key=KEY_A1), "REQ-D-0002")
		self.assertEqual((caught.exception.code, caught.exception.field), (ErrorCode.IDEMPOTENCY_CONFLICT, "idempotency_key"))
		self.assertEqual(counting.calls, ["TR-A01"])
		self.assertEqual(business_counts(drafts.store), (1, 1, 1))
		self.assertEqual(audit_rows(drafts.store)[1][1:3], ("denied", "IDEMPOTENCY_CONFLICT"))

	def test_conflict_with_invisible_source_still_reports_conflict_only(self) -> None:
		drafts = build_drafts()
		drafts.create("STAFF-A1", REQUEST_A01)
		with self.assertRaises(ContractError) as caught:
			drafts.create("STAFF-A1", request_a03(2, KEY_A1), "REQ-D-0002")
		self.assertIs(caught.exception.code, ErrorCode.IDEMPOTENCY_CONFLICT)
		self.assertNotIn("details", caught.exception.to_public_dict())


class ScopeTest(unittest.TestCase):
	def test_same_key_for_another_principal_is_independent(self) -> None:
		drafts = build_drafts()
		drafts.create("STAFF-A1", REQUEST_A01)
		# STAFF-A2 用同一个 key：不是 A1 的重放，也不是冲突，而是按 A2 自己的来源检查
		with self.assertRaises(ContractError) as own_source:
			drafts.create("STAFF-A2", request_a03(2, KEY_A1), "REQ-D-0002")
		self.assertIs(own_source.exception.code, ErrorCode.CONFIRMATION_REQUIRED)
		# STAFF-A2 发和 A1 完全相同的请求：看不到 TR-A01，不会拿到 A1 的 Draft
		with self.assertRaises(ContractError) as not_visible:
			drafts.create("STAFF-A2", REQUEST_A01, "REQ-D-0003")
		self.assertIs(not_visible.exception.code, ErrorCode.RESOURCE_UNAVAILABLE)
		self.assertEqual(business_counts(drafts.store), (1, 1, 1))


# 只在测试里构造：TASK-A02 / RES-A02 下另一份当前版本已确认的转录，让"同 key、不同内容"的两个请求都能通过来源检查
CONFIRMED_A02 = TranscriptRecord("TR-A02X", "ORG-A", "TASK-A02", "RES-A02", 1,
	(TranscriptVersion(1, "示例住户 A02 下午在客厅看报纸。", "STAFF-A1", at(14), "测试构造"),),
	(TranscriptConfirmation(1, "STAFF-A1", at(14, 5)),))
REQUEST_A02X: dict[str, object] = {"resident_id": "RES-A02", "task_id": "TASK-A02", "transcript_id": "TR-A02X",
	"expected_transcript_version": 1, "idempotency_key": KEY_A1}


class RaceTest(unittest.TestCase):
	"""本次调用查完 key（还没有记录）之后、提交之前，另一个调用用同一个 key 先提交了。"""

	def race(self, winner_request: dict[str, object], late_request: dict[str, object]) -> tuple[Drafts, list, object]:
		repo = InMemoryTranscriptRepository(TASKS, TRANSCRIPTS + (CONFIRMED_A02,))
		base = build_drafts(transcript_repo=repo)
		winner: list[object] = []
		hooked = HookedStore(base.store, lambda: winner.append(base.create("STAFF-A1", winner_request, "REQ-D-0001")))
		late = build_drafts(store=base.store, draft_store=hooked, transcript_repo=repo)
		return base, winner, lambda: late.create("STAFF-A1", late_request, "REQ-D-0002")

	def test_concurrent_same_request_becomes_replay(self) -> None:
		base, winner, run_late = self.race(REQUEST_A01, REQUEST_A01)
		result = run_late()
		self.assertEqual((result.draft_id, result.is_replay), (winner[0].draft_id, True))
		self.assertEqual(business_counts(base.store), (1, 1, 1))
		rows = audit_rows(base.store)
		self.assertEqual([row[:2] for row in rows], [("REQ-D-0001", "allowed"), ("REQ-D-0002", "allowed")])
		self.assertEqual(rows[1][3][-1], REPLAY_MARK)

	def test_concurrent_different_request_conflicts(self) -> None:
		base, winner, run_late = self.race(REQUEST_A01, REQUEST_A02X)
		with self.assertRaises(ContractError) as caught:
			run_late()
		self.assertIs(caught.exception.code, ErrorCode.IDEMPOTENCY_CONFLICT)
		self.assertEqual(business_counts(base.store), (1, 1, 1))
		self.assertEqual(base.store.drafts()[0].source.transcript_id, "TR-A01")
		self.assertEqual(audit_rows(base.store)[1][1:3], ("denied", "IDEMPOTENCY_CONFLICT"))


if __name__ == "__main__":
	unittest.main()
