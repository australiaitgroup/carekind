"""第 06 步：把 JSON / SQLite 真实实现接到第 05 步的共用契约测试上运行（不复制断言，只实现 build_* 工厂）。

- JSON：工厂把种子记录写成临时目录里的 JSON 文件，adapter 真的去读这些文件；unavailable=True 时删掉 residents.json
  等文件，让第一次查询读不到文件（真实的"存储故障"）。
- SQLite：工厂在临时目录新建数据库；fail_at 用 tests/adapters/support.py 的触发器 / 改表名在真实事务里制造失败。
- 政策检索（PolicySearchContract）不适用：第 07 步的 W7 bridge 再接。
在 W8 目录运行：.venv/bin/python -m unittest discover -s tests -v
"""

import tempfile
import unittest
from collections.abc import Sequence
from pathlib import Path

from carekind_w8.adapters.json_fixtures import (
	JsonFixtureStore,
	JsonResidentRepository,
	JsonTaskRepository,
	JsonTranscriptRepository,
)
from carekind_w8.ports.records import ResidentRecord, ShiftRecord, TaskRecord, TranscriptRecord
from tests.adapters.support import sqlite_write_side, write_fixture_directory
from tests.contracts.read_contracts import (
	ResidentRepositoryContract,
	TaskRepositoryContract,
	TranscriptRepositoryContract,
)
from tests.contracts.write_contracts import AuditPortContract, DraftUnitOfWorkContract, WriteSide


class TemporaryDirectoryCase(unittest.TestCase):
	def temporary_directory(self) -> Path:
		return Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step06-")))

	def json_store(self, unavailable_file: str | None = None, **records: Sequence[object]) -> JsonFixtureStore:
		directory = write_fixture_directory(self.temporary_directory() / "fixtures", **records)
		if unavailable_file is not None:
			(directory / unavailable_file).unlink()
		return JsonFixtureStore(directory)


class JsonResidentRepositoryTest(ResidentRepositoryContract, TemporaryDirectoryCase):
	def build_resident_repository(
		self, residents: Sequence[ResidentRecord], *, unavailable: bool = False,
	) -> JsonResidentRepository:
		store = self.json_store("residents.json" if unavailable else None, residents=residents)
		return JsonResidentRepository(store)


class JsonTaskRepositoryTest(TaskRepositoryContract, TemporaryDirectoryCase):
	def build_task_repository(
		self, shifts: Sequence[ShiftRecord], tasks: Sequence[TaskRecord], *, unavailable: bool = False,
	) -> JsonTaskRepository:
		return JsonTaskRepository(self.json_store("tasks.json" if unavailable else None, shifts=shifts, tasks=tasks))


class JsonTranscriptRepositoryTest(TranscriptRepositoryContract, TemporaryDirectoryCase):
	def build_transcript_repository(
		self, tasks: Sequence[TaskRecord], transcripts: Sequence[TranscriptRecord], *, unavailable: bool = False,
	) -> JsonTranscriptRepository:
		store = self.json_store("transcripts.json" if unavailable else None, tasks=tasks, transcripts=transcripts)
		return JsonTranscriptRepository(store)


class SqliteDraftUnitOfWorkTest(DraftUnitOfWorkContract, TemporaryDirectoryCase):
	def build_write_side(self, *, fail_at: str | None = None) -> WriteSide:
		return sqlite_write_side(self.temporary_directory(), fail_at)


class SqliteAuditPortTest(AuditPortContract, TemporaryDirectoryCase):
	def build_write_side(self, *, fail_at: str | None = None) -> WriteSide:
		return sqlite_write_side(self.temporary_directory(), fail_at)


if __name__ == "__main__":
	unittest.main()
