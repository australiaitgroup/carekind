"""第 10 步最先完成的两个最小场景：STAFF-A1 依据 TR-A01 v1 创建成功；TR-A02 未确认，不能创建。"""

import unittest

from carekind_w8.domain.errors import ContractError, ErrorCode
from tests.access.support import CLOCK
from tests.drafts.support import REQUEST_A01, REQUEST_A02, audit_rows, build_drafts, business_counts


class MinimalTest(unittest.TestCase):
	def test_a1_creates_draft_from_confirmed_tr_a01(self) -> None:
		drafts = build_drafts()
		created = drafts.create("STAFF-A1", REQUEST_A01)
		self.assertEqual((created.status, created.review_required, created.draft_version, created.is_replay),
			("draft", True, 1, False))
		self.assertEqual((created.created_by, created.created_at), ("STAFF-A1", CLOCK.now()))
		self.assertEqual((created.source.transcript_id, created.source.transcript_version), ("TR-A01", 1))
		self.assertEqual(business_counts(drafts.store), (1, 1, 1))
		self.assertEqual(audit_rows(drafts.store), [("REQ-D-0001", "allowed", None, (created.draft_id, "TR-A01"))])

	def test_unconfirmed_tr_a02_is_rejected(self) -> None:
		drafts = build_drafts()
		with self.assertRaises(ContractError) as caught:
			drafts.create("STAFF-A1", REQUEST_A02)
		self.assertIs(caught.exception.code, ErrorCode.CONFIRMATION_REQUIRED)
		self.assertEqual(business_counts(drafts.store), (0, 0, 0))
		self.assertEqual(audit_rows(drafts.store),
			[("REQ-D-0001", "denied", "CONFIRMATION_REQUIRED", ("RES-A02", "TASK-A02", "TR-A02"))])


if __name__ == "__main__":
	unittest.main()
