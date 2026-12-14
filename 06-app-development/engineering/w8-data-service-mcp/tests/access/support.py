"""第 08 步测试设施：人员资料种子、内存版 PersonnelFacts、固定时钟和内存仓库。

人员和班次分配从第 03 步 fixtures 手工抄写（与 tests/contracts/seed.py 同样的做法）；
test_identity.py 会和 JSON 真实读取的结果逐项核对，防止两边不一致。
规则测试只用内存数据和固定时钟；少量集成测试才读真实 JSON 和临时 SQLite。
"""

from dataclasses import replace

from carekind_w8.access.audit import AuditRecorder
from carekind_w8.access.identity import TrustedIdentity, build_trusted_identity
from carekind_w8.ports.records import PersonnelFacts, PrincipalRecord, ShiftAssignmentRecord, TaskRecord
from tests.contracts.seed import EXAMPLE_NOW, RESIDENTS, SHIFTS, TASKS, TRANSCRIPTS
from tests.fakes.memory_reading import (
	FixedClock,
	InMemoryResidentRepository,
	InMemoryTaskRepository,
	InMemoryTranscriptRepository,
)
from tests.fakes.memory_writing import InMemoryDraftStore

PRINCIPALS: tuple[PrincipalRecord, ...] = (
	PrincipalRecord("STAFF-A1", "示例员工 A1", "staff", "ORG-A", ("SHIFT-A-AM",), ()),
	PrincipalRecord("STAFF-A2", "示例员工 A2", "staff", "ORG-A", ("SHIFT-A-AM",), ()),
	PrincipalRecord("STAFF-B1", "示例员工 B1", "staff", "ORG-B", ("SHIFT-B-AM",), ()),
	PrincipalRecord("FAMILY-A01", "示例家属 A01", "family", "ORG-A", (), ("RES-A01",)),
)
ASSIGNMENTS: tuple[ShiftAssignmentRecord, ...] = (
	ShiftAssignmentRecord("SHIFT-A-AM", "STAFF-A1", ("RES-A01", "RES-A02")),
	ShiftAssignmentRecord("SHIFT-A-AM", "STAFF-A2", ("RES-A03",)),
	ShiftAssignmentRecord("SHIFT-B-AM", "STAFF-B1", ("RES-B01",)),
)
# 只在测试里构造：住户 RES-A01 对 STAFF-A1 可见，但这个任务分配给 STAFF-A2（现有 fixtures 里没有这种组合）
TASK_FOR_OTHER_STAFF: TaskRecord = TaskRecord(
	"TASK-X-A01", "ORG-A", "SHIFT-A-AM", "RES-A01", "STAFF-A2", "构造的任务", "只用于测试：住户可见，但任务分配给别人。",
)
CLOCK: FixedClock = FixedClock(EXAMPLE_NOW)


def personnel_facts(*, principals: tuple[PrincipalRecord, ...] = PRINCIPALS,
		assignments: tuple[ShiftAssignmentRecord, ...] = ASSIGNMENTS) -> PersonnelFacts:
	return PersonnelFacts(
		"memory-seed",
		{record.principal_id: record for record in principals},
		{shift.shift_id: shift for shift in SHIFTS},
		{resident.resident_id: resident for resident in RESIDENTS},
		assignments,
	)


def identity(principal_id: str) -> TrustedIdentity:
	return build_trusted_identity(principal_id, personnel_facts())


def with_principal(principal_id: str, **changes: object) -> tuple[PrincipalRecord, ...]:
	"""把某个人员资料改坏一处，其他保持原样。"""
	return tuple(replace(record, **changes) if record.principal_id == principal_id else record for record in PRINCIPALS)


def residents(*, unavailable: bool = False) -> InMemoryResidentRepository:
	return InMemoryResidentRepository(RESIDENTS, unavailable=unavailable)


def tasks(*, extra: tuple[TaskRecord, ...] = ()) -> InMemoryTaskRepository:
	return InMemoryTaskRepository(SHIFTS, TASKS + extra)


def transcripts() -> InMemoryTranscriptRepository:
	return InMemoryTranscriptRepository(TASKS, TRANSCRIPTS)


def recorder(store: InMemoryDraftStore) -> AuditRecorder:
	return AuditRecorder(store, CLOCK)
