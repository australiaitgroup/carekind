"""第 08 步：统一审计规则。

规则测试用内存 InMemoryDraftStore（它同时是 DraftStore 和 AuditPort）和固定时钟；
最后几项集成测试用临时目录里的真实 SQLite，故障用 tests/adapters/support.install_fault 的触发器制造。
这里没有完整的创建 Draft service：stage_draft 只把一份教学用的草稿记录放进 unit of work，用来检查审计和回滚的顺序。
"""

import tempfile
import unittest
from pathlib import Path

from carekind_w8.access.audit import AuditRecorder, abandon_draft_and_reject, dependency_unavailable, run_audited_read
from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.access.permissions import USE_CASE_CREATE_DRAFT, USE_CASE_RESIDENT
from carekind_w8.adapters.sqlite_store import SqliteDraftStore, create_database, read_database
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import DRAFT_STATUS, ProgressNoteDraftCreated, TranscriptSourceRef
from carekind_w8.ports.interfaces import AuditPort, DraftUnitOfWork
from carekind_w8.ports.records import (
	AccessScope,
	DataAccessError,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyRecord,
	IdempotencyScope,
)
from tests.access.support import CLOCK, identity, recorder, residents
from tests.adapters.support import install_fault
from tests.contracts.seed import EXAMPLE_NOW, RESIDENTS, TRANSCRIPTS
from tests.fakes.memory_writing import InMemoryDraftStore

SOURCE: TranscriptSourceRef = TranscriptSourceRef("TR-A01", 1, "TASK-A01", "RES-A01")


def read_resident_audited(store: AuditPort, principal_id: str, resident_id: str, *, unavailable: bool = False) -> object:
	def read(scope: AccessScope) -> object:
		return residents(unavailable=unavailable).get_resident(resident_id, scope)
	return run_audited_read(AuditRecorder(store, CLOCK), identity(principal_id), USE_CASE_RESIDENT, "req-read-0001",
		(resident_id,), "resident_id", read)


def stage_draft(unit: DraftUnitOfWork, audit: AuditRecorder, staff: TrustedIdentity) -> str:
	"""教学用：把 Draft、版本、幂等记录和成功审计放进同一个 unit of work（不生成正文、不做幂等重放）。"""
	draft_id = unit.next_draft_id()
	result = ProgressNoteDraftCreated(draft_id, 1, DRAFT_STATUS, True, SOURCE, staff.principal_id, EXAMPLE_NOW, False)
	unit.add_draft(DraftRecord(draft_id, staff.organisation_id, SOURCE, DRAFT_STATUS, True, 1, staff.principal_id,
		EXAMPLE_NOW))
	unit.add_draft_version(DraftVersionRecord(draft_id, 1, "教学用的占位草稿正文", staff.principal_id, EXAMPLE_NOW))
	scope = IdempotencyScope(staff.organisation_id, staff.principal_id, USE_CASE_CREATE_DRAFT, "demo-key-0001")
	unit.add_idempotency_record(IdempotencyRecord(scope, "fingerprint-demo", result))
	unit.add_success_audit(audit.draft_success_event(staff, "req-draft-0001", draft_id, SOURCE.transcript_id))
	return draft_id


def create_with_failure(store: InMemoryDraftStore | SqliteDraftStore, failure: ContractError | None) -> ContractError | None:
	"""暂存全部写入后，如果 failure 不为空就模拟"权限已通过但后面业务失败"；否则提交。返回最终要抛出的错误。"""
	audit = AuditRecorder(store, CLOCK)
	staff = identity("STAFF-A1")
	unit = store.begin()
	try:
		draft_id = stage_draft(unit, audit, staff)
		if failure is not None:
			return abandon_draft_and_reject(unit, audit, staff, "req-draft-0001", (draft_id,), failure)
		unit.commit()
	except DataAccessError as error:
		return abandon_draft_and_reject(unit, audit, staff, "req-draft-0001", (SOURCE.transcript_id,),
			dependency_unavailable(error))
	return None


class ReadAuditTest(unittest.TestCase):
	def test_allowed_read_records_who_what_when_and_ids_only(self) -> None:
		store = InMemoryDraftStore()
		self.assertEqual(read_resident_audited(store, "STAFF-A1", "RES-A01").resident_id, "RES-A01")
		(event,) = store.audit_events()
		self.assertEqual((event.principal_id, event.organisation_id, event.use_case, event.request_id),
			("STAFF-A1", "ORG-A", USE_CASE_RESIDENT, "req-read-0001"))
		self.assertEqual((event.outcome, event.error_code, event.resource_ids, event.occurred_at),
			("allowed", None, ("RES-A01",), EXAMPLE_NOW))

	def test_denied_and_unavailable_are_recorded_as_denied(self) -> None:
		for principal_id, resident_id, code in (("FAMILY-A01", "RES-A01", ErrorCode.ACCESS_DENIED),
				("STAFF-A1", "RES-A03", ErrorCode.RESOURCE_UNAVAILABLE)):
			with self.subTest(principal=principal_id):
				store = InMemoryDraftStore()
				with self.assertRaises(ContractError) as caught:
					read_resident_audited(store, principal_id, resident_id)
				self.assertIs(caught.exception.code, code)
				self.assertEqual([(event.outcome, event.error_code) for event in store.audit_events()], [("denied", code)])

	def test_storage_fault_is_recorded_as_failed(self) -> None:
		store = InMemoryDraftStore()
		with self.assertRaises(ContractError) as caught:
			read_resident_audited(store, "STAFF-A1", "RES-A01", unavailable=True)
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual([event.outcome for event in store.audit_events()], ["failed"])

	def test_allowed_audit_failure_returns_no_data(self) -> None:
		store = InMemoryDraftStore(fail_at="record_audit")
		with self.assertRaises(ContractError) as caught:
			read_resident_audited(store, "STAFF-A1", "RES-A01")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIsInstance(caught.exception.__cause__, DataAccessError)
		self.assertEqual(store.audit_events(), ())

	def test_denied_plus_audit_failure_is_dependency_unavailable_but_keeps_original(self) -> None:
		store = InMemoryDraftStore(fail_at="record_audit")
		with self.assertRaises(ContractError) as caught:
			read_resident_audited(store, "FAMILY-A01", "RES-A01")
		error = caught.exception
		self.assertIs(error.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIn("ACCESS_DENIED", error.internal_detail)
		self.assertIn("record_audit", error.internal_detail)
		self.assertIsInstance(error.__cause__, DataAccessError)
		self.assertNotIn("ACCESS_DENIED", str(error.to_public_dict()))

	def test_audit_and_public_errors_contain_no_resident_or_transcript_text(self) -> None:
		store = InMemoryDraftStore()
		read_resident_audited(store, "STAFF-A1", "RES-A01")
		with self.assertRaises(ContractError) as caught:
			read_resident_audited(store, "STAFF-A1", "RES-A03")
		exposed = repr(store.audit_events()) + str(caught.exception.to_public_dict())
		private = [resident.display_name for resident in RESIDENTS]
		private += [note for resident in RESIDENTS for note in resident.daily_preferences]
		private += [version.text for transcript in TRANSCRIPTS for version in transcript.versions]
		self.assertFalse([text for text in private if text in exposed])


class DraftAuditTest(unittest.TestCase):
	def test_success_commits_draft_and_allowed_audit_together(self) -> None:
		store = InMemoryDraftStore()
		self.assertIsNone(create_with_failure(store, None))
		self.assertEqual(len(store.drafts()), 1)
		self.assertEqual([(event.outcome, event.resource_ids[1]) for event in store.audit_events()], [("allowed", "TR-A01")])

	def test_business_failure_after_permission_pass_leaves_no_success_audit(self) -> None:
		store = InMemoryDraftStore()
		failure = ContractError(ErrorCode.CONFIRMATION_REQUIRED, field="transcript_id")
		self.assertIs(create_with_failure(store, failure), failure)
		self.assertEqual((store.drafts(), store.draft_versions(), store.idempotency_records()), ((), (), ()))
		self.assertEqual([(event.outcome, event.error_code) for event in store.audit_events()],
			[("denied", ErrorCode.CONFIRMATION_REQUIRED)])

	def test_write_faults_leave_only_a_failed_audit(self) -> None:
		for point in ("add_idempotency_record", "add_success_audit", "commit_midway"):
			with self.subTest(fault=point):
				store = InMemoryDraftStore(fail_at=point)
				error = create_with_failure(store, None)
				self.assertIs(error.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
				self.assertEqual((store.drafts(), store.draft_versions(), store.idempotency_records()), ((), (), ()))
				self.assertEqual([event.outcome for event in store.audit_events()], ["failed"])

	def test_rejection_with_audit_failure_writes_nothing(self) -> None:
		store = InMemoryDraftStore(fail_at="record_audit")
		error = create_with_failure(store, ContractError(ErrorCode.VERSION_CONFLICT))
		self.assertIs(error.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIn("VERSION_CONFLICT", error.internal_detail)
		self.assertEqual((store.drafts(), store.audit_events()), ((), ()))


class SqliteAuditIntegrationTest(unittest.TestCase):
	"""集成：同样的规则在真实 SQLite（临时目录）里成立。"""

	def setUp(self) -> None:
		self.directory = tempfile.TemporaryDirectory()
		self.database: Path = create_database(Path(self.directory.name) / "audit.sqlite3")

	def tearDown(self) -> None:
		self.directory.cleanup()

	def test_allowed_read_is_written_to_audit_table(self) -> None:
		read_resident_audited(SqliteDraftStore(self.database), "STAFF-A1", "RES-A01")
		(row,) = read_database(self.database).audit_events
		self.assertEqual((row.outcome, row.principal_id, row.resource_ids), ("allowed", "STAFF-A1", ("RES-A01",)))

	def test_allowed_audit_failure_returns_no_data(self) -> None:
		install_fault(self.database, "add_success_audit")
		with self.assertRaises(ContractError) as caught:
			read_resident_audited(SqliteDraftStore(self.database), "STAFF-A1", "RES-A01")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(read_database(self.database).audit_events, ())

	def test_denied_plus_audit_failure(self) -> None:
		install_fault(self.database, "record_audit")
		with self.assertRaises(ContractError) as caught:
			read_resident_audited(SqliteDraftStore(self.database), "STAFF-A1", "RES-A03")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIn("RESOURCE_UNAVAILABLE", caught.exception.internal_detail)
		self.assertEqual(read_database(self.database).audit_events, ())

	def test_draft_success_and_business_failure(self) -> None:
		store = SqliteDraftStore(self.database)
		self.assertIsNone(create_with_failure(store, None))
		create_with_failure(store, ContractError(ErrorCode.CONFIRMATION_REQUIRED))
		contents = read_database(self.database)
		self.assertEqual(len(contents.drafts), 1)
		self.assertEqual([event.outcome for event in contents.audit_events], ["allowed", "denied"])

	def test_commit_fault_leaves_only_failed_audit(self) -> None:
		install_fault(self.database, "commit_midway")
		error = create_with_failure(SqliteDraftStore(self.database), None)
		self.assertIs(error.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		contents = read_database(self.database)
		self.assertEqual((contents.drafts, contents.versions, contents.idempotency_records), ((), (), ()))
		self.assertEqual([event.outcome for event in contents.audit_events], ["failed"])


if __name__ == "__main__":
	unittest.main()
