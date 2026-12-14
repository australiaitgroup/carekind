"""第 06 步：JSON 读取实现特有的行为（共用契约之外）。

负例都在临时目录里从正式 fixtures 复制后修改，不写回 fixtures/。
"""

import json
import tempfile
import unittest
from pathlib import Path

from carekind_w8.adapters.json_fixtures import (
	SNAPSHOT_FILES,
	JsonFixtureStore,
	JsonResidentRepository,
	JsonTranscriptRepository,
	default_fixture_directory,
)
from carekind_w8.ports.records import DataAccessError
from tests.adapters.support import REAL_FIXTURES, copy_real_fixtures
from tests.contracts import seed


class JsonCase(unittest.TestCase):
	def copied_fixtures(self) -> Path:
		temporary = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step06-json-")))
		return copy_real_fixtures(temporary / "fixtures")

	def edit_json(self, path: Path, change: object) -> None:
		data = json.loads(path.read_text(encoding="utf-8"))
		change(data)
		path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

	def assert_load_fails(self, directory: Path, *fragments: str) -> DataAccessError:
		repository = JsonResidentRepository(JsonFixtureStore(directory))
		with self.assertRaises(DataAccessError) as caught:
			repository.get_resident("RES-A01", seed.SCOPE_STAFF_A1)
		for fragment in fragments:
			self.assertIn(fragment, caught.exception.cause_category)
		return caught.exception


class RealFixturesTest(JsonCase):
	def test_default_directory_is_the_w8_fixtures(self) -> None:
		self.assertEqual(default_fixture_directory(), REAL_FIXTURES)

	def test_real_files_become_the_same_records_as_the_seed(self) -> None:
		store = JsonFixtureStore()
		residents, transcripts = JsonResidentRepository(store), JsonTranscriptRepository(store)
		self.assertEqual(residents.get_resident("RES-A01", seed.SCOPE_STAFF_A1), seed.RESIDENTS[0])
		self.assertIsNone(residents.get_resident("RES-A03", seed.SCOPE_STAFF_A1))
		self.assertIsNone(residents.get_resident("RES-A99", seed.SCOPE_STAFF_A1))
		tr_a03 = transcripts.get_transcript("TR-A03", seed.SCOPE_STAFF_A2)
		self.assertEqual(tr_a03, next(item for item in seed.TRANSCRIPTS if item.transcript_id == "TR-A03"))
		self.assertEqual(tr_a03.versions[1].created_at.utcoffset().total_seconds(), 11 * 3600)

	def test_snapshot_identifies_the_files_it_was_read_from(self) -> None:
		snapshot = JsonFixtureStore().load()
		self.assertEqual((snapshot.dataset_id, snapshot.dataset_version), ("w8-teaching-fixtures", "1.0.0"))
		self.assertEqual([name for name, _ in snapshot.file_sha256], list(SNAPSHOT_FILES))
		self.assertRegex(snapshot.snapshot_id, r"^[0-9a-f]{16}$")
		self.assertEqual(snapshot.changed_files(), ())

	def test_ids_are_never_used_as_paths(self) -> None:
		repository = JsonResidentRepository(JsonFixtureStore())
		for odd_id in ("../manifest.json", "/etc/hosts", "residents.json"):
			with self.subTest(resident_id=odd_id):
				self.assertIsNone(repository.get_resident(odd_id, seed.SCOPE_STAFF_A1))


class BrokenFilesTest(JsonCase):
	def test_each_missing_file_is_reported_not_treated_as_empty(self) -> None:
		for name in SNAPSHOT_FILES:
			with self.subTest(missing=name):
				directory = self.copied_fixtures()
				(directory / name).unlink()
				self.assert_load_fails(directory, "文件缺失", name)

	def test_missing_directory_is_reported(self) -> None:
		self.assert_load_fails(Path(tempfile.gettempdir()) / "w8-no-such-fixtures-dir", "文件缺失")

	def test_corrupted_json_is_reported(self) -> None:
		directory = self.copied_fixtures()
		(directory / "tasks.json").write_text('[{"task_id": "TASK-A01",', encoding="utf-8")
		self.assert_load_fails(directory, "JSON 格式损坏", "tasks.json")

	def test_invalid_data_is_reported_with_file_record_and_field(self) -> None:
		cases = {
			"偏好不是列表": ("residents.json", lambda data: data[0].update(daily_preferences="温水"),
				("residents.json", "RES-A01", "daily_preferences")),
			"班次时间没有时区": ("shifts.json", lambda data: data[0].update(starts_at="2026-12-11T07:00:00"),
				("shifts.json", "SHIFT-A-AM", "starts_at")),
			"缺少 assigned_staff_id": ("tasks.json", lambda data: data[1].pop("assigned_staff_id"),
				("tasks.json", "TASK-A02", "assigned_staff_id")),
			"当前版本不存在": ("transcripts.json", lambda data: data[2].update(current_version=3),
				("transcripts.json", "TR-A03", "current_version")),
			"版本号是 true": ("transcripts.json", lambda data: data[0]["versions"][0].update(version=True),
				("TR-A01", "version")),
			"住户 ID 重复": ("residents.json", lambda data: data.append(dict(data[0])), ("RES-A01", "ID 重复")),
			"不是合成数据": ("manifest.json", lambda data: data.update(synthetic=False), ("manifest.json", "synthetic")),
		}
		for label, (name, change, fragments) in cases.items():
			with self.subTest(case=label):
				directory = self.copied_fixtures()
				self.edit_json(directory / name, change)
				error = self.assert_load_fails(directory, "数据无效", *fragments)
				# 错误说明只有文件、ID、字段，不带转录正文或住户资料
				self.assertNotIn("吐司", str(error))
				self.assertNotIn("温水", str(error))

	def test_failed_load_is_not_cached(self) -> None:
		directory = self.copied_fixtures()
		saved = (directory / "residents.json").read_bytes()
		(directory / "residents.json").unlink()
		repository = JsonResidentRepository(JsonFixtureStore(directory))
		with self.assertRaises(DataAccessError):
			repository.get_resident("RES-A01", seed.SCOPE_STAFF_A1)
		(directory / "residents.json").write_bytes(saved)
		self.assertIsNotNone(repository.get_resident("RES-A01", seed.SCOPE_STAFF_A1))


class FixedSnapshotTest(JsonCase):
	"""本课的教学边界：一次进程只用第一次读取的快照；磁盘上改了文件，要重启（新建 store）才会读到。"""

	def add_confirmed_version_3(self, data: list[dict[str, object]]) -> None:
		tr_a03 = data[2]
		tr_a03["versions"].append({"version": 3, "text": "合成示例：第 3 版", "created_by": "STAFF-A2",
			"created_at": "2026-12-11T12:00:00+11:00", "note": "测试用编辑"})
		tr_a03["current_version"] = 3

	def test_changes_on_disk_do_not_reach_a_loaded_snapshot(self) -> None:
		directory = self.copied_fixtures()
		store = JsonFixtureStore(directory)
		transcripts = JsonTranscriptRepository(store)
		before = store.load()
		self.assertEqual(transcripts.get_transcript("TR-A03", seed.SCOPE_STAFF_A2).current_version, 2)
		self.edit_json(directory / "transcripts.json", self.add_confirmed_version_3)
		# 同一进程（同一个 store）里仍是快照里的版本 2；快照能发现文件变了，但不会自己更新
		self.assertEqual(transcripts.get_transcript("TR-A03", seed.SCOPE_STAFF_A2).current_version, 2)
		self.assertIs(store.load(), before)
		self.assertEqual(before.changed_files(), ("transcripts.json",))
		# "重启"：新建 store 才读到版本 3，快照编号也变了
		restarted = JsonFixtureStore(directory)
		self.assertEqual(JsonTranscriptRepository(restarted).get_transcript("TR-A03", seed.SCOPE_STAFF_A2).current_version, 3)
		self.assertNotEqual(restarted.load().snapshot_id, before.snapshot_id)

	def test_constructing_a_store_does_not_read_files(self) -> None:
		directory = self.copied_fixtures()
		store = JsonFixtureStore(directory)
		(directory / "residents.json").unlink()
		with self.assertRaises(DataAccessError):
			store.load()


if __name__ == "__main__":
	unittest.main()
