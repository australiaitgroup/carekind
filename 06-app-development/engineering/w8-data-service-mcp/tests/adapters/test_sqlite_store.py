"""第 06 步：SQLite 写入实现特有的行为（共用契约之外）。全部在临时目录里建库，不碰课堂数据库。"""

import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path

from carekind_w8.adapters.sqlite_store import SqliteDraftStore, create_database, read_database
from carekind_w8.domain.errors import ErrorCode
from carekind_w8.ports.records import DataAccessError, IdempotencyKeyTaken
from tests.adapters.support import count_rows, install_fault
from tests.contracts import seed
from tests.contracts.write_contracts import REQUEST_A1_TR_A01, denied_event, idempotency_scope, stage_creation

W8_DIR: Path = Path(__file__).resolve().parents[2]
EMPTY: dict[str, int] = {"drafts": 0, "draft_versions": 0, "idempotency_records": 0, "audit_events": 0}
ONE_OF_EACH: dict[str, int] = {"drafts": 1, "draft_versions": 1, "idempotency_records": 1, "audit_events": 1}


class SqliteCase(unittest.TestCase):
	def new_database(self) -> Path:
		directory = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step06-db-")))
		return create_database(directory / "test.sqlite3")

	def save_one(self, store: SqliteDraftStore, request_id: str = "REQ-T-0001") -> str:
		with store.begin() as unit:
			record = stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, request_id)
			unit.commit()
		return record.result.draft_id


class CreateAndOpenTest(SqliteCase):
	def test_existing_file_is_never_overwritten(self) -> None:
		database = self.new_database()
		SqliteDraftStore(database).record(denied_event("REQ-T-0002", ErrorCode.ACCESS_DENIED))
		before = database.read_bytes()
		with self.assertRaises(FileExistsError):
			create_database(database)
		self.assertEqual(database.read_bytes(), before)
		self.assertEqual(count_rows(database)["audit_events"], 1)

	def test_opening_a_missing_database_is_an_error(self) -> None:
		with self.assertRaises(DataAccessError):
			SqliteDraftStore(Path(tempfile.gettempdir()) / "w8-no-such-dir" / "missing.sqlite3")


class PersistenceTest(SqliteCase):
	def test_new_connection_reads_back_identical_records(self) -> None:
		database = self.new_database()
		with SqliteDraftStore(database).begin() as unit:
			record = stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-T-0003")
			unit.commit()
		contents = read_database(database)
		self.assertEqual(contents.idempotency_records, (record,))
		self.assertEqual(contents.drafts[0].source, record.result.source)
		# 时间和时区原样保留
		self.assertEqual(contents.drafts[0].created_at, seed.EXAMPLE_NOW)
		self.assertEqual(contents.drafts[0].created_at.utcoffset(), seed.EXAMPLE_NOW.utcoffset())
		self.assertEqual(contents.audit_events[0].resource_ids, (record.result.draft_id, "TR-A01"))

	def test_another_process_reads_the_saved_rows(self) -> None:
		database = self.new_database()
		draft_id = self.save_one(SqliteDraftStore(database))
		probe = (
			"import json, sys\n"
			"from pathlib import Path\n"
			"from carekind_w8.adapters.sqlite_store import read_database\n"
			"contents = read_database(Path(sys.argv[1]))\n"
			"print(json.dumps({'drafts': [d.draft_id for d in contents.drafts], 'created_at': contents.drafts[0].created_at.isoformat(),"
			" 'counts': [len(contents.drafts), len(contents.versions), len(contents.idempotency_records), len(contents.audit_events)]}))\n"
		)
		completed = subprocess.run(
			[sys.executable, "-B", "-c", probe, str(database)], capture_output=True, text=True, check=True, cwd=W8_DIR,
		)
		self.assertEqual(json.loads(completed.stdout), {
			"drafts": [draft_id], "created_at": "2026-12-11T16:00:00+11:00", "counts": [1, 1, 1, 1],
		})


class RollbackTest(SqliteCase):
	def test_failures_leave_no_row_in_any_of_the_four_tables(self) -> None:
		for point in ("add_draft", "add_draft_version", "commit_midway", "add_idempotency_record", "add_success_audit"):
			with self.subTest(fail_at=point):
				database = self.new_database()
				install_fault(database, point)
				with self.assertRaises(DataAccessError), SqliteDraftStore(database).begin() as unit:
					stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-T-0004")
					unit.commit()
				self.assertEqual(count_rows(database), EMPTY)

	def test_failure_audit_is_saved_after_the_rollback(self) -> None:
		database = self.new_database()
		install_fault(database, "commit_midway")
		store = SqliteDraftStore(database)
		with self.assertRaises(DataAccessError), store.begin() as unit:
			stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-T-0005")
			unit.commit()
		store.record(denied_event("REQ-T-0005", ErrorCode.DEPENDENCY_UNAVAILABLE, outcome="failed"))
		self.assertEqual(count_rows(database), {**EMPTY, "audit_events": 1})
		self.assertEqual([(event.outcome, event.error_code) for event in read_database(database).audit_events],
			[("failed", ErrorCode.DEPENDENCY_UNAVAILABLE)])

	def test_rolled_back_id_is_not_reused_after_reopening(self) -> None:
		database = self.new_database()
		with SqliteDraftStore(database).begin() as unit:
			abandoned = unit.next_draft_id()
		reopened_id = self.save_one(SqliteDraftStore(database))
		self.assertEqual((abandoned, reopened_id), ("DRAFT-DB-0001", "DRAFT-DB-0002"))


class IdempotencyRaceTest(SqliteCase):
	def test_two_connections_interleaved_only_one_commit_wins(self) -> None:
		database = self.new_database()
		first, second = SqliteDraftStore(database).begin(), SqliteDraftStore(database).begin()
		# 两边都先查：都还没有记录，所以"先查询再写入"挡不住
		scope = idempotency_scope(seed.SCOPE_STAFF_A1, REQUEST_A1_TR_A01.idempotency_key)
		for unit in (first, second):
			self.assertIsNone(unit.find_idempotency_record(scope))
			stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-T-0006")
		first.commit()
		with self.assertRaises(IdempotencyKeyTaken) as caught:
			second.commit()
		self.assertEqual(caught.exception.scope, scope)
		self.assertEqual(count_rows(database), ONE_OF_EACH)

	def test_threads_committing_at_the_same_moment(self) -> None:
		for round_number in range(5):
			with self.subTest(round=round_number):
				database = self.new_database()
				barrier, outcomes = threading.Barrier(2), []

				def attempt() -> None:
					unit = SqliteDraftStore(database).begin()
					stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-T-0007")
					barrier.wait()
					try:
						unit.commit()
						outcomes.append("committed")
					except IdempotencyKeyTaken:
						outcomes.append("key taken")

				threads = [threading.Thread(target=attempt) for _ in range(2)]
				for thread in threads:
					thread.start()
				for thread in threads:
					thread.join()
				self.assertEqual(sorted(outcomes), ["committed", "key taken"])
				self.assertEqual(count_rows(database), ONE_OF_EACH)


class DatabaseConstraintsTest(SqliteCase):
	"""绕过 adapter 直接写 SQL：确认数据库自己的约束也会拒绝，而不是只靠 Python 代码检查。"""

	def raw(self, database: Path) -> sqlite3.Connection:
		connection = sqlite3.connect(database, isolation_level=None)
		connection.execute("PRAGMA foreign_keys = ON")
		return connection

	def test_draft_without_its_current_version_is_rejected_at_commit(self) -> None:
		database = self.new_database()
		with closing(self.raw(database)) as connection:
			connection.execute("BEGIN")
			connection.execute(
				"INSERT INTO drafts VALUES ('D-1', 'ORG-A', 'TR-A01', 1, 'TASK-A01', 'RES-A01', 'draft', 1, 1, 'STAFF-A1', ?)",
				(seed.EXAMPLE_NOW.isoformat(),))
			with self.assertRaises(sqlite3.IntegrityError):
				connection.execute("COMMIT")
			connection.execute("ROLLBACK")
		self.assertEqual(count_rows(database), EMPTY)

	def test_only_pending_drafts_and_consistent_audits_are_accepted(self) -> None:
		database = self.new_database()
		with closing(self.raw(database)) as connection:
			for sql in (
				"INSERT INTO drafts VALUES ('D-2', 'ORG-A', 'TR-A01', 1, 'TASK-A01', 'RES-A01', 'final', 1, 1, 'STAFF-A1', 'x')",
				"INSERT INTO audit_events (request_id, occurred_at, organisation_id, principal_id, use_case, outcome,"
				" error_code, resource_ids) VALUES ('R', 'x', 'ORG-A', 'STAFF-A1', 'getResidentContext', 'denied', NULL, '[]')",
			):
				with self.subTest(sql=sql[:40]), self.assertRaises(sqlite3.IntegrityError):
					connection.execute(sql)


if __name__ == "__main__":
	unittest.main()
