"""第 08 步：创建 Draft 前的来源检查（纯规则）。只检查，不生成 Draft 正文、不写数据、不做幂等重放。"""

import unittest
from dataclasses import replace

from carekind_w8.access.permissions import USE_CASE_CREATE_DRAFT, data_scope_for
from carekind_w8.access.source_checks import (
	STATE_CONFIRMED,
	STATE_NEEDS_RECONFIRM,
	STATE_UNCONFIRMED,
	check_draft_sources,
	check_sources_match,
	confirmation_state,
)
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import CreateProgressNoteDraftInput, TranscriptSourceRef
from tests.access.support import identity, residents, tasks, transcripts
from tests.contracts.seed import RESIDENTS, TASKS, TRANSCRIPTS


def transcript(transcript_id: str) -> object:
	return next(item for item in TRANSCRIPTS if item.transcript_id == transcript_id)


def check_for(principal_id: str, resident_id: str, task_id: str, transcript_id: str,
		expected_version: int = 1) -> TranscriptSourceRef:
	"""按可信身份的范围取回三个来源（取不到就是 None），再交给纯检查。"""
	scope = data_scope_for(identity(principal_id), USE_CASE_CREATE_DRAFT)
	request = CreateProgressNoteDraftInput(resident_id, task_id, transcript_id, expected_version, "demo-key-0001")
	return check_draft_sources(request, residents().get_resident(resident_id, scope), tasks().get_task(task_id, scope),
		transcripts().get_transcript(transcript_id, scope))


class TranscriptStateTest(unittest.TestCase):
	def test_three_states(self) -> None:
		self.assertEqual(confirmation_state(transcript("TR-A01")), STATE_CONFIRMED)
		self.assertEqual(confirmation_state(transcript("TR-A02")), STATE_UNCONFIRMED)
		self.assertEqual(confirmation_state(transcript("TR-A03")), STATE_NEEDS_RECONFIRM)


class DraftSourceCheckTest(unittest.TestCase):
	def assert_code(self, code: ErrorCode, *args: object) -> ContractError:
		with self.assertRaises(ContractError) as caught:
			check_for(*args)
		self.assertIs(caught.exception.code, code)
		return caught.exception

	def test_confirmed_current_version_passes(self) -> None:
		self.assertEqual(check_for("STAFF-A1", "RES-A01", "TASK-A01", "TR-A01"),
			TranscriptSourceRef("TR-A01", 1, "TASK-A01", "RES-A01"))

	def test_unconfirmed_needs_confirmation(self) -> None:
		self.assert_code(ErrorCode.CONFIRMATION_REQUIRED, "STAFF-A1", "RES-A02", "TASK-A02", "TR-A02")

	def test_v1_confirmation_is_not_v2_confirmation(self) -> None:
		error = self.assert_code(ErrorCode.CONFIRMATION_REQUIRED, "STAFF-A2", "RES-A03", "TASK-A03", "TR-A03", 2)
		self.assertIn("v2", error.internal_detail)

	def test_stale_expected_version_reports_current_version(self) -> None:
		error = self.assert_code(ErrorCode.VERSION_CONFLICT, "STAFF-A2", "RES-A03", "TASK-A03", "TR-A03", 1)
		self.assertEqual(error.to_public_dict()["details"], {"current_transcript_version": 2})

	def test_invisible_transcript_is_unavailable_before_any_version_check(self) -> None:
		# STAFF-A1 看不到 TR-A03：即使版本号也不对，也不能透露版本或确认状态
		error = self.assert_code(ErrorCode.RESOURCE_UNAVAILABLE, "STAFF-A1", "RES-A01", "TASK-A01", "TR-A03", 1)
		self.assertNotIn("details", error.to_public_dict())

	def test_other_staff_resident_is_unavailable(self) -> None:
		error = self.assert_code(ErrorCode.RESOURCE_UNAVAILABLE, "STAFF-A1", "RES-A03", "TASK-A03", "TR-A03", 2)
		self.assertEqual(error.field, "resident_id")

	def test_cross_resident_link_is_blocked(self) -> None:
		error = self.assert_code(ErrorCode.INVALID_ARGUMENT, "STAFF-A1", "RES-A02", "TASK-A01", "TR-A01")
		self.assertEqual(error.field, "task_id")

	def test_cross_task_link_is_blocked(self) -> None:
		error = self.assert_code(ErrorCode.INVALID_ARGUMENT, "STAFF-A1", "RES-A01", "TASK-A01", "TR-A02")
		self.assertEqual(error.field, "transcript_id")

	def test_cross_organisation_is_unavailable_through_scope(self) -> None:
		self.assert_code(ErrorCode.RESOURCE_UNAVAILABLE, "STAFF-B1", "RES-A01", "TASK-A01", "TR-A01")

	def test_cross_organisation_records_are_rejected_by_pure_check(self) -> None:
		# 防御：即使上游错误地交来了不同机构的记录，纯检查也拒绝
		resident_b = next(item for item in RESIDENTS if item.resident_id == "RES-B01")
		task_a = next(item for item in TASKS if item.task_id == "TASK-A01")
		with self.assertRaises(ContractError) as caught:
			check_sources_match(replace(resident_b, resident_id="RES-A01"), task_a, transcript("TR-A01"))
		self.assertEqual((caught.exception.code, caught.exception.field), (ErrorCode.INVALID_ARGUMENT, "resident_id"))

	def test_public_errors_never_contain_transcript_text(self) -> None:
		texts = [version.text for item in TRANSCRIPTS for version in item.versions]
		cases = (("STAFF-A1", "RES-A02", "TASK-A02", "TR-A02", 1), ("STAFF-A2", "RES-A03", "TASK-A03", "TR-A03", 1),
			("STAFF-A1", "RES-A01", "TASK-A01", "TR-A02", 1), ("STAFF-A1", "RES-A01", "TASK-A01", "TR-A03", 1))
		for case in cases:
			with self.subTest(case=case), self.assertRaises(ContractError) as caught:
				check_for(*case)
			exposed = str(caught.exception.to_public_dict()) + caught.exception.internal_detail
			self.assertFalse(any(text in exposed for text in texts))


if __name__ == "__main__":
	unittest.main()
