"""真实 fixtures JSON + 临时 SQLite：新连接 / 新进程读回、重启后重放、故障回滚加独立 failed 审计、两个独立连接或进程竞争同一个 key。

"当前版本"来自 JSON 固定快照：这里的竞争只针对 SQLite 里的防重复提交记录，不代表解决了生产环境实时修改转录的并发问题。
"""

import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from carekind_w8.access.audit import REPLAY_MARK
from carekind_w8.adapters.sqlite_store import read_database
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.wiring import build_draft_session, open_audit_store
from tests.access.support import CLOCK
from tests.adapters.support import REAL_FIXTURES, copy_real_fixtures, count_rows, install_fault
from tests.drafts.sqlite_race import race_processes, run_racer
from tests.drafts.support import KEY_A1, REQUEST_A01

W8_DIR: Path = REAL_FIXTURES.parent
# 同 key、不同内容：STAFF-A1 拿 KEY_A1 去创建 TR-A02（未确认）。冲突先于来源检查
REQUEST_A02_SAME_KEY: dict[str, object] = {"resident_id": "RES-A02", "task_id": "TASK-A02", "transcript_id": "TR-A02",
	"expected_transcript_version": 1, "idempotency_key": KEY_A1}

def confirmed_tr_a02_copy(directory: Path) -> Path:
	copy_real_fixtures(directory)
	path = directory / "transcripts.json"
	records = json.loads(path.read_text(encoding="utf-8"))
	for record in records:
		if record["transcript_id"] == "TR-A02":
			record["confirmations"] = [{"version": 1, "confirmed_by": "STAFF-A1", "confirmed_at": "2026-12-11T09:05:00+11:00"}]
	path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
	return directory


READ_BACK_SCRIPT: str = """
import json, sys
from pathlib import Path
from carekind_w8.adapters.sqlite_store import read_database
contents = read_database(Path(sys.argv[1]))
print(json.dumps({"drafts": [[d.draft_id, d.status, d.review_required, d.current_version] for d in contents.drafts],
	"versions": len(contents.versions), "idempotency": len(contents.idempotency_records),
	"audit": [[e.outcome, list(e.resource_ids)] for e in contents.audit_events]}))
"""


class SqliteCase(unittest.TestCase):
	def setUp(self) -> None:
		directory = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step10-")))
		self.database: Path = directory / "drafts.sqlite3"
		open_audit_store(self.database)

	def create(self, request: dict[str, object], request_id: str, principal_id: str = "STAFF-A1") -> object:
		# 每次调用都新建 store 和 session：相当于新的连接，状态只在数据库文件里
		session = build_draft_session(principal_id, open_audit_store(self.database), clock=CLOCK)
		return session.service.create_progress_note_draft(session.identity, request_id, request)

	def counts(self) -> tuple[int, int, int, int]:
		rows = count_rows(self.database)
		return rows["drafts"], rows["draft_versions"], rows["idempotency_records"], rows["audit_events"]


class PersistenceTest(SqliteCase):
	def test_read_back_from_another_process(self) -> None:
		created = self.create(REQUEST_A01, "REQ-S-0001")
		output = subprocess.run([sys.executable, "-c", READ_BACK_SCRIPT, str(self.database)], cwd=W8_DIR,
			capture_output=True, text=True, check=True).stdout
		seen = json.loads(output)
		self.assertEqual(seen["drafts"], [[created.draft_id, "draft", True, 1]])
		self.assertEqual((seen["versions"], seen["idempotency"]), (1, 1))
		self.assertEqual(seen["audit"], [["allowed", [created.draft_id, "TR-A01"]]])

	def test_replay_after_restart(self) -> None:
		first = self.create(REQUEST_A01, "REQ-S-0001")
		again = self.create(REQUEST_A01, "REQ-S-0002")
		self.assertEqual((again.draft_id, again.created_at, again.is_replay), (first.draft_id, first.created_at, True))
		self.assertEqual(self.counts(), (1, 1, 1, 2))
		self.assertEqual(read_database(self.database).audit_events[1].resource_ids[-1], REPLAY_MARK)

	def test_conflict_after_restart(self) -> None:
		self.create(REQUEST_A01, "REQ-S-0001")
		with self.assertRaises(ContractError) as caught:
			self.create(REQUEST_A02_SAME_KEY, "REQ-S-0002")
		self.assertIs(caught.exception.code, ErrorCode.IDEMPOTENCY_CONFLICT)
		self.assertEqual(self.counts(), (1, 1, 1, 2))


class FaultTest(SqliteCase):
	def test_faults_leave_no_partial_writes_and_one_failed_audit(self) -> None:
		for point in ("add_success_audit", "add_draft", "commit_midway", "add_idempotency_record"):
			with self.subTest(point=point):
				self.setUp()
				install_fault(self.database, point)
				with self.assertRaises(ContractError) as caught:
					self.create(REQUEST_A01, "REQ-S-0001")
				self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
				self.assertEqual(self.counts(), (0, 0, 0, 1))
				event = read_database(self.database).audit_events[0]
				self.assertEqual((event.outcome, event.resource_ids), ("failed", ("RES-A01", "TASK-A01", "TR-A01")))

	def test_existing_draft_survives_later_fault(self) -> None:
		first = self.create(REQUEST_A01, "REQ-S-0001")
		install_fault(self.database, "add_draft")
		with self.assertRaises(ContractError):
			self.create(dict(REQUEST_A01, idempotency_key="idem-A1-TR-A01-0002"), "REQ-S-0002")
		self.assertEqual(self.counts(), (1, 1, 1, 2))
		self.assertEqual(read_database(self.database).drafts[0].draft_id, first.draft_id)


class RaceTest(SqliteCase):
	def race_threads(self, late_request: dict[str, object], fixtures: Path | None = None) -> list[tuple[str, str, bool]]:
		barrier = threading.Barrier(2)
		results: list[tuple[str, str, bool]] = [("error", "NOT_RUN", False)] * 2
		requests = (REQUEST_A01, late_request)

		def run(index: int) -> None:
			results[index] = run_racer(self.database, "STAFF-A1", requests[index], f"REQ-R-000{index + 1}",
				lambda: barrier.wait(20), fixtures)

		threads = [threading.Thread(target=run, args=(index,)) for index in range(2)]
		for thread in threads:
			thread.start()
		for thread in threads:
			thread.join(timeout=60)
		return results

	def test_two_connections_same_request_one_draft_one_replay(self) -> None:
		results = self.race_threads(REQUEST_A01)
		self.assertEqual(sorted(result[2] for result in results), [False, True])
		self.assertEqual(len({result[1] for result in results}), 1)
		self.assertEqual(self.counts(), (1, 1, 1, 2))

	def test_two_connections_different_request_one_draft_one_conflict(self) -> None:
		# 正式 fixtures 里只有 TR-A01 能通过来源检查；在临时副本里给 TR-A02 补一条确认，让两个不同请求都能走到提交
		fixtures = confirmed_tr_a02_copy(self.database.parent / "fixtures-copy")
		results = self.race_threads(REQUEST_A02_SAME_KEY, fixtures)
		self.assertEqual(self.counts()[:3], (1, 1, 1))
		outcomes = sorted(results)
		self.assertEqual([outcome[0] for outcome in outcomes], ["error", "ok"])
		self.assertEqual(outcomes[0][1], "IDEMPOTENCY_CONFLICT")
		self.assertEqual(read_database(self.database).drafts[0].draft_id, outcomes[1][1])

	def test_two_processes_same_request_one_draft_one_replay(self) -> None:
		results = race_processes(self.database, [("STAFF-A1", REQUEST_A01, "REQ-P-0001"),
			("STAFF-A1", REQUEST_A01, "REQ-P-0002")])
		self.assertEqual(sorted(result[2] for result in results.values()), [False, True])
		self.assertEqual(len({result[1] for result in results.values()}), 1)
		self.assertEqual(self.counts(), (1, 1, 1, 2))


if __name__ == "__main__":
	unittest.main()
