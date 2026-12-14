"""第 05 步：Draft 写入边界（DraftUnitOfWork）、幂等记录和审计（AuditPort）的共用契约测试。

具体测试类实现 build_write_side(fail_at)：返回 DraftStore、AuditPort，以及一个"读回已提交数据"的函数。
- fail_at 是要注入故障的位置（名字见 FAILURE_POINTS）；实现做不到某个注入点时，那项测试对它不适用。
- read_back 只给测试看最终数据：内存 fake 直接读字典，第 06 步的 SQLite adapter 可以另开连接查询。
stage_creation 只是测试用的写入示范，不是 service：它不检查角色、确认状态、版本或分配范围。
"""

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass

from carekind_w8.domain.errors import ErrorCode
from carekind_w8.domain.models import DRAFT_STATUS, CreateProgressNoteDraftInput, ProgressNoteDraftCreated, TranscriptSourceRef
from carekind_w8.ports.interfaces import AuditPort, DraftStore, DraftUnitOfWork
from carekind_w8.ports.records import (
	USE_CASE_CREATE_DRAFT,
	AccessScope,
	AuditEvent,
	DataAccessError,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyKeyTaken,
	IdempotencyRecord,
	IdempotencyScope,
)
from tests.contracts import seed

FAILURE_POINTS: tuple[str, ...] = (
	"find_idempotency_record", "add_draft", "add_draft_version", "add_idempotency_record",
	"add_success_audit", "commit_midway", "record_audit",
)

REQUEST_A1_TR_A01 = CreateProgressNoteDraftInput("RES-A01", "TASK-A01", "TR-A01", 1, "idem-A1-TR-A01-0001")
# 同一个 key，内容不同（换成 TR-A02）
REQUEST_A1_SAME_KEY_OTHER_CONTENT = CreateProgressNoteDraftInput("RES-A02", "TASK-A02", "TR-A02", 1, "idem-A1-TR-A01-0001")


@dataclass(frozen=True)
class StoredWrites:
	drafts: tuple[DraftRecord, ...]
	versions: tuple[DraftVersionRecord, ...]
	idempotency_records: tuple[IdempotencyRecord, ...]
	audit_events: tuple[AuditEvent, ...]


NOTHING_STORED = StoredWrites((), (), (), ())


@dataclass(frozen=True)
class WriteSide:
	drafts: DraftStore
	audit: AuditPort
	read_back: Callable[[], StoredWrites]


def idempotency_scope(scope: AccessScope, key: str) -> IdempotencyScope:
	return IdempotencyScope(scope.organisation_id, scope.principal_id, USE_CASE_CREATE_DRAFT, key)


def transcript_text(transcript_id: str, version: int) -> str:
	transcript = next(item for item in seed.TRANSCRIPTS if item.transcript_id == transcript_id)
	return next(item.text for item in transcript.versions if item.version == version)


def stage_creation(
	unit: DraftUnitOfWork, request: CreateProgressNoteDraftInput, scope: AccessScope, request_id: str,
) -> IdempotencyRecord:
	"""按约定暂存一次成功创建需要的四样东西：Draft、初始版本、幂等记录、成功审计。"""
	draft_id = unit.next_draft_id()
	source = TranscriptSourceRef(request.transcript_id, request.expected_transcript_version, request.task_id, request.resident_id)
	principal_id, organisation_id = scope.principal_id, scope.organisation_id
	result = ProgressNoteDraftCreated(draft_id, 1, DRAFT_STATUS, True, source, principal_id, seed.EXAMPLE_NOW, False)
	record = IdempotencyRecord(idempotency_scope(scope, request.idempotency_key), request.request_fingerprint(), result)
	unit.add_draft(DraftRecord(draft_id, organisation_id, source, DRAFT_STATUS, True, 1, principal_id, seed.EXAMPLE_NOW))
	body = transcript_text(request.transcript_id, request.expected_transcript_version)
	unit.add_draft_version(DraftVersionRecord(draft_id, 1, body, principal_id, seed.EXAMPLE_NOW))
	unit.add_idempotency_record(record)
	unit.add_success_audit(AuditEvent(
		request_id, seed.EXAMPLE_NOW, organisation_id, principal_id, USE_CASE_CREATE_DRAFT, "allowed", None,
		(draft_id, request.transcript_id),
	))
	return record


def denied_event(request_id: str, code: ErrorCode, outcome: str = "denied") -> AuditEvent:
	return AuditEvent(
		request_id, seed.EXAMPLE_NOW, "ORG-A", "STAFF-A1", USE_CASE_CREATE_DRAFT, outcome, code, ("TR-A02",),
	)


class DraftUnitOfWorkContract:
	def build_write_side(self, *, fail_at: str | None = None) -> WriteSide:
		raise NotImplementedError

	def commit_creation(self, side: WriteSide, request: CreateProgressNoteDraftInput, scope: AccessScope) -> IdempotencyRecord:
		with side.drafts.begin() as unit:
			record = stage_creation(unit, request, scope, "REQ-TEST-0001")
			unit.commit()
		return record

	def test_success_commits_all_four_together(self) -> None:
		side = self.build_write_side()
		record = self.commit_creation(side, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1)
		stored = side.read_back()
		draft_id = record.result.draft_id
		self.assertEqual([draft.draft_id for draft in stored.drafts], [draft_id])
		self.assertEqual(stored.drafts[0].status, "draft")
		self.assertIs(stored.drafts[0].review_required, True)
		self.assertEqual([(version.draft_id, version.draft_version) for version in stored.versions], [(draft_id, 1)])
		self.assertEqual(stored.versions[0].body, transcript_text("TR-A01", 1))
		self.assertEqual(stored.idempotency_records, (record,))
		self.assertEqual([(event.outcome, event.resource_ids) for event in stored.audit_events],
			[("allowed", (draft_id, "TR-A01"))])

	def test_leaving_without_commit_stores_nothing(self) -> None:
		side = self.build_write_side()
		with side.drafts.begin() as unit:
			stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-TEST-0002")
		self.assertEqual(side.read_back(), NOTHING_STORED)

	def test_failure_midway_leaves_no_partial_writes(self) -> None:
		for point in ("add_draft", "add_draft_version", "add_idempotency_record", "commit_midway"):
			with self.subTest(fail_at=point):
				side = self.build_write_side(fail_at=point)
				with self.assertRaises(DataAccessError), side.drafts.begin() as unit:
					stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-TEST-0003")
					unit.commit()
				self.assertEqual(side.read_back(), NOTHING_STORED, "不能留下半条 Draft、版本或成功记录")

	def test_success_audit_failure_rolls_back_everything(self) -> None:
		side = self.build_write_side(fail_at="add_success_audit")
		with self.assertRaises(DataAccessError), side.drafts.begin() as unit:
			stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-TEST-0004")
			unit.commit()
		self.assertEqual(side.read_back(), NOTHING_STORED)

	def test_draft_without_initial_version_cannot_commit(self) -> None:
		side = self.build_write_side()
		source = TranscriptSourceRef("TR-A01", 1, "TASK-A01", "RES-A01")
		with self.assertRaises(ValueError), side.drafts.begin() as unit:
			draft_id = unit.next_draft_id()
			unit.add_draft(DraftRecord(draft_id, "ORG-A", source, DRAFT_STATUS, True, 1, "STAFF-A1", seed.EXAMPLE_NOW))
			unit.commit()
		self.assertEqual(side.read_back(), NOTHING_STORED)

	def test_success_audit_inside_unit_must_be_allowed(self) -> None:
		side = self.build_write_side()
		with self.assertRaises(ValueError), side.drafts.begin() as unit:
			unit.add_success_audit(denied_event("REQ-TEST-0005", ErrorCode.CONFIRMATION_REQUIRED))
		self.assertEqual(side.read_back(), NOTHING_STORED)

	def test_idempotency_lookup_is_scoped(self) -> None:
		side = self.build_write_side()
		record = self.commit_creation(side, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1)
		key = REQUEST_A1_TR_A01.idempotency_key
		with side.drafts.begin() as unit:
			self.assertEqual(unit.find_idempotency_record(idempotency_scope(seed.SCOPE_STAFF_A1, key)), record)
			# 同一个 key：换主体、换机构、换用例都查不到
			self.assertIsNone(unit.find_idempotency_record(idempotency_scope(seed.SCOPE_STAFF_A2, key)))
			self.assertIsNone(unit.find_idempotency_record(IdempotencyScope("ORG-B", "STAFF-A1", USE_CASE_CREATE_DRAFT, key)))
			self.assertIsNone(unit.find_idempotency_record(IdempotencyScope("ORG-A", "STAFF-A1", "searchPolicy", key)))

	def test_record_tells_same_request_from_different_request(self) -> None:
		side = self.build_write_side()
		self.commit_creation(side, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1)
		with side.drafts.begin() as unit:
			stored = unit.find_idempotency_record(idempotency_scope(seed.SCOPE_STAFF_A1, REQUEST_A1_TR_A01.idempotency_key))
		retry = dataclasses.replace(REQUEST_A1_TR_A01)
		# 同 key 同请求 → 指纹相同，service 返回 stored.result（is_replay=true）；同 key 不同请求 → IDEMPOTENCY_CONFLICT
		self.assertEqual(stored.request_fingerprint, retry.request_fingerprint())
		self.assertNotEqual(stored.request_fingerprint, REQUEST_A1_SAME_KEY_OTHER_CONTENT.request_fingerprint())
		self.assertIs(stored.result.is_replay, False)

	def test_second_commit_with_taken_key_changes_nothing(self) -> None:
		side = self.build_write_side()
		first = self.commit_creation(side, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1)
		with self.assertRaises(IdempotencyKeyTaken), side.drafts.begin() as unit:
			stage_creation(unit, REQUEST_A1_SAME_KEY_OTHER_CONTENT, seed.SCOPE_STAFF_A1, "REQ-TEST-0006")
			unit.commit()
		stored = side.read_back()
		self.assertEqual([draft.draft_id for draft in stored.drafts], [first.result.draft_id])
		self.assertEqual(stored.idempotency_records, (first,))
		self.assertEqual(len(stored.audit_events), 1)

	def test_same_key_for_different_principals_does_not_collide(self) -> None:
		side = self.build_write_side()
		request_a2 = CreateProgressNoteDraftInput("RES-A03", "TASK-A03", "TR-A03", 1, REQUEST_A1_TR_A01.idempotency_key)
		self.commit_creation(side, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1)
		self.commit_creation(side, request_a2, seed.SCOPE_STAFF_A2)
		self.assertEqual(len(side.read_back().drafts), 2)

	def test_lookup_failure_is_not_reported_as_no_record(self) -> None:
		side = self.build_write_side(fail_at="find_idempotency_record")
		with self.assertRaises(DataAccessError), side.drafts.begin() as unit:
			unit.find_idempotency_record(idempotency_scope(seed.SCOPE_STAFF_A1, "idem-A1-TR-A01-0001"))

	def test_rolled_back_draft_id_is_not_reused(self) -> None:
		side = self.build_write_side()
		with side.drafts.begin() as unit:
			abandoned_id = unit.next_draft_id()
		record = self.commit_creation(side, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1)
		self.assertNotEqual(record.result.draft_id, abandoned_id)


class AuditPortContract:
	def build_write_side(self, *, fail_at: str | None = None) -> WriteSide:
		raise NotImplementedError

	def test_denial_is_audited_without_any_draft(self) -> None:
		side = self.build_write_side()
		event = denied_event("REQ-TEST-0101", ErrorCode.CONFIRMATION_REQUIRED)
		side.audit.record(event)
		self.assertEqual(side.read_back(), StoredWrites((), (), (), (event,)))

	def test_failed_transaction_can_still_leave_a_failure_audit(self) -> None:
		side = self.build_write_side(fail_at="add_success_audit")
		with self.assertRaises(DataAccessError), side.drafts.begin() as unit:
			stage_creation(unit, REQUEST_A1_TR_A01, seed.SCOPE_STAFF_A1, "REQ-TEST-0102")
			unit.commit()
		failure = denied_event("REQ-TEST-0102", ErrorCode.DEPENDENCY_UNAVAILABLE, outcome="failed")
		side.audit.record(failure)
		self.assertEqual(side.read_back(), StoredWrites((), (), (), (failure,)))

	def test_audit_write_failure_is_reported(self) -> None:
		side = self.build_write_side(fail_at="record_audit")
		with self.assertRaises(DataAccessError):
			side.audit.record(denied_event("REQ-TEST-0103", ErrorCode.ACCESS_DENIED))
		self.assertEqual(side.read_back(), NOTHING_STORED)
