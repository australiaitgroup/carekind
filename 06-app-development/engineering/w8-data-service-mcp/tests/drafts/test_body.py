"""固定模板正文：存进版本 1 的正文能逐行核对，SHA-256 能用转录原文重新算出来，不含任务标题或住户资料。"""

import hashlib
import unittest

from carekind_w8.domain.models import TranscriptSourceRef
from carekind_w8.services.draft_body import (
	BODY_HEADER,
	BODY_NOTICE,
	HASH_LABEL,
	TEXT_HEADING,
	render_draft_body,
	transcript_text_sha256,
)
from tests.contracts.seed import RESIDENTS, TASKS, TRANSCRIPTS
from tests.drafts.support import REQUEST_A01, build_drafts

TR_A01 = next(item for item in TRANSCRIPTS if item.transcript_id == "TR-A01")
TR_A01_TEXT: str = TR_A01.versions[0].text


def stored_body() -> str:
	drafts = build_drafts()
	drafts.create("STAFF-A1", REQUEST_A01)
	return drafts.store.draft_versions()[0].body


class BodyTest(unittest.TestCase):
	def test_template_lines(self) -> None:
		lines = stored_body().split("\n")
		self.assertEqual(lines[:4], [BODY_HEADER, BODY_NOTICE, "", "来源信息："])
		self.assertEqual(lines[4:7], ["- 住户：RES-A01", "- 任务：TASK-A01", "- 转录：TR-A01 第 1 版（当前版本）"])
		self.assertEqual(lines[7], "- 这一版的确认：STAFF-A1，2026-12-11T08:45:00+11:00")
		self.assertEqual(lines[-2:], [f"{TEXT_HEADING}：", TR_A01_TEXT])

	def test_hash_can_be_recomputed_from_transcript_text(self) -> None:
		hash_line = next(line for line in stored_body().split("\n") if line.startswith(f"- {HASH_LABEL}："))
		recorded = hash_line.split("：", 1)[1]
		self.assertEqual(recorded, hashlib.sha256(TR_A01_TEXT.encode("utf-8")).hexdigest())
		self.assertEqual(recorded, transcript_text_sha256(TR_A01_TEXT))

	def test_hash_is_not_the_request_fingerprint(self) -> None:
		drafts = build_drafts()
		drafts.create("STAFF-A1", REQUEST_A01)
		fingerprint = drafts.store.idempotency_records()[0].request_fingerprint
		self.assertNotIn(fingerprint, drafts.store.draft_versions()[0].body)

	def test_no_task_title_or_resident_profile(self) -> None:
		# 只看模板部分：转录原文本身提到住户名是照录，不算模板加的内容
		body = stored_body().removesuffix(TR_A01_TEXT)
		task = next(item for item in TASKS if item.task_id == "TASK-A01")
		resident = next(item for item in RESIDENTS if item.resident_id == "RES-A01")
		for invented in (task.title, task.details, resident.display_name, resident.room, *resident.daily_preferences):
			self.assertNotIn(invented, body)

	def test_same_source_gives_same_body(self) -> None:
		self.assertEqual(stored_body(), stored_body())

	def test_mismatched_source_is_refused(self) -> None:
		stale = TranscriptSourceRef("RES-A01", "TASK-A01", "TR-A01", 2)
		with self.assertRaises(ValueError):
			render_draft_body(TR_A01, stale)


if __name__ == "__main__":
	unittest.main()
