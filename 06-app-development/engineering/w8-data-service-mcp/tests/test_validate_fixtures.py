"""第 03 步：合成数据校验器的测试。

负例都在临时目录里从正式 fixtures/ 复制后再改坏，正式数据不受影响。
在 W8 目录运行：.venv/bin/python -m unittest discover -s tests -v
"""

import contextlib
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any

from carekind_w8.cli import validate_fixtures as vf

FIXTURES_DIR: Path = Path(__file__).resolve().parents[1] / "fixtures"


def read(directory: Path, name: str) -> Any:
	return json.loads((directory / name).read_text(encoding="utf-8"))


def write(directory: Path, name: str, data: Any) -> None:
	(directory / name).write_text(json.dumps(data, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8")


def find(records: list[dict[str, Any]], id_field: str, record_id: str) -> dict[str, Any]:
	return next(record for record in records if record[id_field] == record_id)


class BrokenCopy:
	"""把正式 fixtures 复制到临时目录，改坏一处，再运行校验。"""

	def __init__(self, test: unittest.TestCase) -> None:
		self.temp = tempfile.TemporaryDirectory()
		test.addCleanup(self.temp.cleanup)
		self.dir = Path(self.temp.name) / "fixtures"
		shutil.copytree(FIXTURES_DIR, self.dir)

	def edit(self, name: str, change: Callable[[Any], None]) -> "BrokenCopy":
		data = read(self.dir, name)
		change(data)
		write(self.dir, name, data)
		return self

	def validate(self) -> vf.ValidationReport:
		return vf.validate_fixtures_dir(self.dir)


def fixture_hashes() -> dict[str, str]:
	return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(FIXTURES_DIR.glob("*.json"))}


class NormalFixturesTest(unittest.TestCase):
	def test_official_fixtures_pass(self) -> None:
		report = vf.validate_fixtures_dir(FIXTURES_DIR)
		self.assertEqual([issue.format() for issue in report.issues], [])
		self.assertTrue(report.relations_checked)

	def test_three_transcript_states_are_all_valid(self) -> None:
		# 未确认、修改后待重新确认都是合法教学状态，不能被当成坏数据
		report = vf.validate_fixtures_dir(FIXTURES_DIR)
		states = {transcript_id: state for transcript_id, state, _ in report.transcript_states}
		self.assertEqual(states, {
			"TR-A01": vf.STATE_CONFIRMED,
			"TR-A02": vf.STATE_UNCONFIRMED,
			"TR-A03": vf.STATE_NEEDS_RECONFIRM,
		})

	def test_old_confirmation_is_not_applied_to_new_version(self) -> None:
		transcripts = read(FIXTURES_DIR, "transcripts.json")
		edited = find(transcripts, "transcript_id", "TR-A03")
		self.assertEqual(edited["current_version"], 2)
		self.assertEqual([c["version"] for c in edited["confirmations"]], [1])

	def test_same_organisation_is_not_assignment(self) -> None:
		# 机构 A 里有一位住户没有分配给员工 A1
		shift = find(read(FIXTURES_DIR, "shifts.json"), "shift_id", "SHIFT-A-AM")
		assigned_to_a1 = {rid for a in shift["assignments"] if a["staff_id"] == "STAFF-A1" for rid in a["resident_ids"]}
		org_a_residents = {r["resident_id"] for r in read(FIXTURES_DIR, "residents.json") if r["organisation_id"] == "ORG-A"}
		self.assertIn("RES-A03", org_a_residents - assigned_to_a1)

	def test_cli_exit_code_zero_and_files_unchanged(self) -> None:
		before = fixture_hashes()
		with contextlib.redirect_stdout(io.StringIO()) as output:
			exit_code = vf.main(["--fixtures", str(FIXTURES_DIR)])
		self.assertEqual(exit_code, 0)
		self.assertIn("结果：通过", output.getvalue())
		self.assertEqual(fixture_hashes(), before)


class BrokenFixturesTest(unittest.TestCase):
	def assert_issue(self, report: vf.ValidationReport, file: str, record_id: str, field: str, reason_part: str) -> None:
		matching = [
			issue for issue in report.issues
			if issue.file == file and issue.record_id == record_id and issue.field == field and reason_part in issue.reason
		]
		self.assertTrue(matching, "没有找到预期错误，实际错误：\n" + "\n".join(issue.format() for issue in report.issues))
		self.assertFalse(report.is_valid)

	def test_duplicate_id(self) -> None:
		def add_duplicate(residents: list[dict[str, Any]]) -> None:
			residents.append(dict(find(residents, "resident_id", "RES-A01")))

		def bump_count(manifest: dict[str, Any]) -> None:
			find(manifest["files"], "file", "residents.json")["record_count"] += 1

		report = BrokenCopy(self).edit("residents.json", add_duplicate).edit("manifest.json", bump_count).validate()
		self.assert_issue(report, "residents.json", "RES-A01", "resident_id", "ID 重复")
		self.assertEqual(len(report.issues), 1)

	def test_missing_resident_reference(self) -> None:
		def point_to_missing(tasks: list[dict[str, Any]]) -> None:
			find(tasks, "task_id", "TASK-A01")["resident_id"] = "RES-A99"

		report = BrokenCopy(self).edit("tasks.json", point_to_missing).validate()
		self.assert_issue(report, "tasks.json", "TASK-A01", "resident_id", "RES-A99 不存在")

	def test_task_and_resident_in_different_organisations(self) -> None:
		def move_resident(residents: list[dict[str, Any]]) -> None:
			find(residents, "resident_id", "RES-A02")["organisation_id"] = "ORG-B"

		report = BrokenCopy(self).edit("residents.json", move_resident).validate()
		self.assert_issue(report, "tasks.json", "TASK-A02", "resident_id", "属于 ORG-B，与本记录的机构 ORG-A 不一致")

	def test_transcript_resident_differs_from_task(self) -> None:
		def change_resident(transcripts: list[dict[str, Any]]) -> None:
			find(transcripts, "transcript_id", "TR-A01")["resident_id"] = "RES-A02"

		report = BrokenCopy(self).edit("transcripts.json", change_resident).validate()
		self.assert_issue(report, "transcripts.json", "TR-A01", "resident_id", "任务 TASK-A01 的 resident_id 是 RES-A01")

	def test_current_version_missing(self) -> None:
		def point_to_v3(transcripts: list[dict[str, Any]]) -> None:
			find(transcripts, "transcript_id", "TR-A03")["current_version"] = 3

		report = BrokenCopy(self).edit("transcripts.json", point_to_v3).validate()
		self.assert_issue(report, "transcripts.json", "TR-A03", "current_version", "versions 里没有这个版本")

	def test_confirmation_points_to_missing_version(self) -> None:
		def confirm_v5(transcripts: list[dict[str, Any]]) -> None:
			find(transcripts, "transcript_id", "TR-A01")["confirmations"][0]["version"] = 5

		report = BrokenCopy(self).edit("transcripts.json", confirm_v5).validate()
		self.assert_issue(report, "transcripts.json", "TR-A01", "confirmations[0].version", "确认指向 v5")

	def test_staff_without_assignment_cannot_own_task(self) -> None:
		def reassign(tasks: list[dict[str, Any]]) -> None:
			find(tasks, "task_id", "TASK-A03")["assigned_staff_id"] = "STAFF-A1"

		report = BrokenCopy(self).edit("tasks.json", reassign).validate()
		self.assert_issue(report, "tasks.json", "TASK-A03", "assigned_staff_id", "同一机构不等于已分配")

	def test_broken_shape_skips_relation_checks(self) -> None:
		copy = BrokenCopy(self)
		(copy.dir / "tasks.json").write_text("[{", encoding="utf-8")
		report = copy.validate()
		self.assert_issue(report, "tasks.json", "—", "—", "不是合法 JSON")
		self.assertFalse(report.relations_checked)

	def test_cli_exit_code_nonzero_on_error(self) -> None:
		def point_to_missing(tasks: list[dict[str, Any]]) -> None:
			find(tasks, "task_id", "TASK-A01")["resident_id"] = "RES-A99"

		copy = BrokenCopy(self).edit("tasks.json", point_to_missing)
		with contextlib.redirect_stdout(io.StringIO()) as output:
			exit_code = vf.main(["--fixtures", str(copy.dir)])
		self.assertEqual(exit_code, 1)
		self.assertIn("tasks.json · TASK-A01 · resident_id", output.getvalue())

	def test_cli_missing_directory(self) -> None:
		with contextlib.redirect_stderr(io.StringIO()):
			exit_code = vf.main(["--fixtures", str(Path(tempfile.gettempdir()) / "no-such-w8-fixtures-dir")])
		self.assertEqual(exit_code, 2)


if __name__ == "__main__":
	unittest.main()
