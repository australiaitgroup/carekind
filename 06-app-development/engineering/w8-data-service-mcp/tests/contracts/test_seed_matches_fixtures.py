"""第 05 步：核对契约测试的种子数据（seed.py）与第 03 步 fixtures、W7 已保存的检索记录一致。

fake 本身不读文件；这里由测试只读打开 JSON 做比对，防止手工抄写的种子和正式样本悄悄不一致。
不修改 fixtures 或 W7 的任何文件。
"""

import json
import unittest
from pathlib import Path

from carekind_w8.domain.models import to_json_data
from tests.contracts import seed

W8_DIR: Path = Path(__file__).resolve().parents[2]
FIXTURES: Path = W8_DIR / "fixtures"
W7_RUN: Path = W8_DIR.parent / "w7-policy-rag" / "runs" / "retrieval-demo-001" / "retrieval.json"


def load(name: str) -> list[dict[str, object]]:
	return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class SeedMatchesFixturesTest(unittest.TestCase):
	def test_records_match_fixture_json_field_by_field(self) -> None:
		# 记录的字段名与 fixtures 相同，所以转成 JSON 数据后可以直接比较；班次的 assignments 属于可信身份，单独核对
		shifts_without_assignments = [{k: v for k, v in item.items() if k != "assignments"} for item in load("shifts.json")]
		for name, records, expected in (
			("residents.json", seed.RESIDENTS, load("residents.json")),
			("shifts.json", seed.SHIFTS, shifts_without_assignments),
			("tasks.json", seed.TASKS, load("tasks.json")),
			("transcripts.json", seed.TRANSCRIPTS, load("transcripts.json")),
		):
			with self.subTest(file=name):
				self.assertEqual(to_json_data(records), expected)

	def test_scopes_match_fixture_assignments(self) -> None:
		principals = {item["principal_id"]: item for item in load("principals.json")}
		for shift in load("shifts.json"):
			for assignment in shift["assignments"]:
				staff_id = assignment["staff_id"]
				scope = seed.STAFF_SCOPES[staff_id]
				with self.subTest(staff=staff_id):
					self.assertEqual(scope.organisation_id, principals[staff_id]["organisation_id"])
					self.assertEqual(
						[(item.shift_id, list(item.resident_ids)) for item in scope.assignments],
						[(shift["shift_id"], assignment["resident_ids"])],
					)

	def test_policy_hits_match_saved_w7_run(self) -> None:
		run = json.loads(W7_RUN.read_text(encoding="utf-8"))
		self.assertEqual((run["question"], run["role"], run["as_of"]), (seed.POLICY_QUESTION, "family", "2026-12-07"))
		self.assertEqual(run["index"]["manifest_sha256"], seed.POLICY_INDEX.manifest_sha256)
		saved = [
			(match["rank"], round(match["score"], 4), match["chunk_id"], match["text"], match["start_char"], match["end_char"],
				match["effective_date"])
			for match in run["matches"]
		]
		prepared = [
			(hit.rank, hit.relevance_score, hit.source.chunk_id, hit.text, hit.source.start_char, hit.source.end_char,
				hit.effective_date)
			for hit in seed.FAMILY_VISITING_HITS
		]
		self.assertEqual(prepared, saved)
