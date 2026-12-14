"""存储和审计故障：草稿事务整体撤销（本次没有新增业务记录），失败审计在草稿事务结束后单独写；已有草稿不受后来的故障影响。"""

import unittest

from carekind_w8.domain.errors import ContractError, ErrorCode
from tests.access.support import residents
from tests.drafts.support import REQUEST_A01, REQUEST_A02, audit_rows, build_drafts, business_counts
from tests.fakes.memory_writing import InMemoryDraftStore

# 草稿事务里的写入点：任何一个失败，Draft、版本、防重复提交记录、成功审计都不留下
TRANSACTION_POINTS: tuple[str, ...] = (
	"find_idempotency_record", "add_draft", "add_draft_version", "add_idempotency_record",
	"add_success_audit", "commit_midway",
)


class StorageFailureTest(unittest.TestCase):
	def test_each_transaction_point_rolls_back_all_four_records(self) -> None:
		for point in TRANSACTION_POINTS:
			with self.subTest(point=point):
				drafts = build_drafts(store=InMemoryDraftStore(fail_at=point))
				with self.assertRaises(ContractError) as caught:
					drafts.create("STAFF-A1", REQUEST_A01)
				self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
				self.assertEqual(business_counts(drafts.store), (0, 0, 0))
				# 成功审计随事务撤销；留下的只有一行独立写入的 failed
				self.assertEqual(audit_rows(drafts.store),
					[("REQ-D-0001", "failed", "DEPENDENCY_UNAVAILABLE", ("RES-A01", "TASK-A01", "TR-A01"))])

	def test_repository_unavailable_is_failed_not_unavailable_resource(self) -> None:
		drafts = build_drafts(resident_repo=residents(unavailable=True))
		with self.assertRaises(ContractError) as caught:
			drafts.create("STAFF-A1", REQUEST_A01)
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(business_counts(drafts.store), (0, 0, 0))
		self.assertEqual(audit_rows(drafts.store)[0][1], "failed")


class AuditFailureTest(unittest.TestCase):
	def test_rejection_audit_failure_becomes_dependency_unavailable(self) -> None:
		drafts = build_drafts(store=InMemoryDraftStore(fail_at="record_audit"))
		with self.assertRaises(ContractError) as caught:
			drafts.create("STAFF-A1", REQUEST_A02)
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIn("CONFIRMATION_REQUIRED", caught.exception.internal_detail)
		self.assertIsNotNone(caught.exception.__cause__)
		self.assertEqual((business_counts(drafts.store), audit_rows(drafts.store)), ((0, 0, 0), []))


class ExistingDraftTest(unittest.TestCase):
	def test_existing_draft_survives_later_failure(self) -> None:
		drafts = build_drafts()
		first = drafts.create("STAFF-A1", REQUEST_A01)
		drafts.store.fail_at = "add_draft"
		other = dict(REQUEST_A01, idempotency_key="idem-A1-TR-A01-0002")
		with self.assertRaises(ContractError):
			drafts.create("STAFF-A1", other, "REQ-D-0002")
		self.assertEqual(business_counts(drafts.store), (1, 1, 1))
		self.assertEqual(drafts.store.drafts()[0].draft_id, first.draft_id)
		self.assertEqual([row[1] for row in audit_rows(drafts.store)], ["allowed", "failed"])

	def test_replay_audit_failure_keeps_draft(self) -> None:
		drafts = build_drafts()
		first = drafts.create("STAFF-A1", REQUEST_A01)
		drafts.store.fail_at = "record_audit"
		with self.assertRaises(ContractError) as caught:
			drafts.create("STAFF-A1", REQUEST_A01, "REQ-D-0002")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(business_counts(drafts.store), (1, 1, 1))
		self.assertEqual(drafts.store.drafts()[0].draft_id, first.draft_id)
		drafts.store.fail_at = None
		again = drafts.create("STAFF-A1", REQUEST_A01, "REQ-D-0003")
		self.assertEqual((again.draft_id, again.is_replay), (first.draft_id, True))

	def test_draft_ids_are_not_reused_after_rollback(self) -> None:
		drafts = build_drafts(store=InMemoryDraftStore(fail_at="add_success_audit"))
		with self.assertRaises(ContractError):
			drafts.create("STAFF-A1", REQUEST_A01)
		drafts.store.fail_at = None
		created = drafts.create("STAFF-A1", REQUEST_A01, "REQ-D-0002")
		# 第一次分到的编号已用掉（允许空号），第二次拿新编号
		self.assertEqual(created.draft_id, "DRAFT-MEM-0002")


if __name__ == "__main__":
	unittest.main()
