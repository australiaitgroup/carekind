"""输入、角色和来源检查：每种拒绝都写一行 denied 审计，且本次没有新增 Draft、版本或防重复提交记录。"""

import unittest

from carekind_w8.domain.errors import ContractError, ErrorCode
from tests.drafts.support import REQUEST_A01, audit_rows, build_drafts, business_counts, request_a03


class RejectionCase(unittest.TestCase):
	def assert_rejected(self, principal_id: str, request: object, code: ErrorCode) -> ContractError:
		drafts = build_drafts()
		with self.assertRaises(ContractError) as caught:
			drafts.create(principal_id, request)
		self.assertIs(caught.exception.code, code)
		self.assertEqual(business_counts(drafts.store), (0, 0, 0))
		rows = audit_rows(drafts.store)
		self.assertEqual([row[1:3] for row in rows], [("denied", code.value)])
		self.rows = rows
		return caught.exception


class SourceTest(RejectionCase):
	def test_tr_a03_current_v2_not_confirmed(self) -> None:
		# 契约 D5：只确认过 v1，当前是 v2
		error = self.assert_rejected("STAFF-A2", request_a03(2, "idem-A2-TR-A03-v2"), ErrorCode.CONFIRMATION_REQUIRED)
		self.assertEqual(error.field, "transcript_id")

	def test_tr_a03_old_version_conflicts(self) -> None:
		# 契约 D6：按 v1 创建，但当前已是 v2；只对能看到 TR-A03 的人透露当前版本
		error = self.assert_rejected("STAFF-A2", request_a03(1, "idem-A2-TR-A03-v1"), ErrorCode.VERSION_CONFLICT)
		self.assertEqual(error.public_details, {"current_transcript_version": 2})

	def test_staff_without_access_gets_resource_unavailable(self) -> None:
		error = self.assert_rejected("STAFF-A1", request_a03(2, "idem-A1-TR-A03"), ErrorCode.RESOURCE_UNAVAILABLE)
		self.assertEqual(error.public_details, {})
		self.assertEqual(self.rows[0][3], ("RES-A03", "TASK-A03", "TR-A03"))

	def test_visible_but_mismatched_sources(self) -> None:
		# 三个来源 STAFF-A1 都能看到，但 TASK-A02 不属于 RES-A01 / TR-A01
		request = dict(REQUEST_A01, task_id="TASK-A02")
		error = self.assert_rejected("STAFF-A1", request, ErrorCode.INVALID_ARGUMENT)
		self.assertEqual(error.field, "task_id")


class RoleAndInputTest(RejectionCase):
	def test_family_is_denied(self) -> None:
		self.assert_rejected("FAMILY-A01", REQUEST_A01, ErrorCode.ACCESS_DENIED)

	def test_forged_fields_are_rejected(self) -> None:
		for field, value in (("confirmed", True), ("role", "staff"), ("status", "approved"), ("reviewer", "STAFF-A2"),
				("principal_id", "STAFF-A2"), ("review_required", False)):
			with self.subTest(field=field):
				error = self.assert_rejected("STAFF-A1", dict(REQUEST_A01, **{field: value}), ErrorCode.INVALID_ARGUMENT)
				self.assertEqual(error.field, field)

	def test_bool_version_is_rejected(self) -> None:
		error = self.assert_rejected("STAFF-A1", dict(REQUEST_A01, expected_transcript_version=True),
			ErrorCode.INVALID_ARGUMENT)
		self.assertEqual(error.field, "expected_transcript_version")

	def test_non_object_request_is_rejected_without_resource_ids(self) -> None:
		self.assert_rejected("STAFF-A1", ["RES-A01"], ErrorCode.INVALID_ARGUMENT)
		self.assertEqual(self.rows[0][3], ())


if __name__ == "__main__":
	unittest.main()
