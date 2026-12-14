"""第 10 步测试设施：用内存实现和固定时钟组装 CreateDraftService，以及制造"两个调用同时提交同一个 key"的包装。

多数测试用 InMemoryDraftStore（它同时是 DraftStore 和 AuditPort，可用 fail_at 注入一次写入故障）；
真实 SQLite 的集成和并发测试在 test_sqlite_integration.py。故障只在这里和 tests/adapters/support.py 制造，service 里没有开关。
"""

from collections.abc import Callable
from dataclasses import dataclass
from types import TracebackType

from carekind_w8.access.audit import AuditRecorder
from carekind_w8.domain.models import ProgressNoteDraftCreated
from carekind_w8.ports.interfaces import DraftStore, DraftUnitOfWork, ResidentRepository, TranscriptRepository
from carekind_w8.ports.records import IdempotencyRecord, IdempotencyScope
from carekind_w8.services.create_draft import CreateDraftService
from tests.access.support import CLOCK, identity, residents, tasks, transcripts
from tests.fakes.memory_writing import InMemoryDraftStore

KEY_A1: str = "idem-A1-TR-A01-0001"
# 契约 D1：STAFF-A1 依据 TR-A01 v1（当前版本，已确认）
REQUEST_A01: dict[str, object] = {"resident_id": "RES-A01", "task_id": "TASK-A01", "transcript_id": "TR-A01",
	"expected_transcript_version": 1, "idempotency_key": KEY_A1}
# 契约 D4：TR-A02 当前 v1 没有确认
REQUEST_A02: dict[str, object] = {"resident_id": "RES-A02", "task_id": "TASK-A02", "transcript_id": "TR-A02",
	"expected_transcript_version": 1, "idempotency_key": "idem-A1-TR-A02-0001"}


def request_a03(version: int, key: str) -> dict[str, object]:
	return {"resident_id": "RES-A03", "task_id": "TASK-A03", "transcript_id": "TR-A03",
		"expected_transcript_version": version, "idempotency_key": key}


@dataclass
class Drafts:
	store: InMemoryDraftStore
	service: CreateDraftService

	def create(self, principal_id: str, request: object, request_id: str = "REQ-D-0001") -> ProgressNoteDraftCreated:
		return self.service.create_progress_note_draft(identity(principal_id), request_id, request)


def build_drafts(*, store: InMemoryDraftStore | None = None, draft_store: DraftStore | None = None,
		resident_repo: ResidentRepository | None = None, transcript_repo: TranscriptRepository | None = None) -> Drafts:
	"""draft_store 默认就是 store；需要包装（例如制造竞争）时单独传入，审计仍写进 store。"""
	audit_store = store or InMemoryDraftStore()
	service = CreateDraftService(resident_repo or residents(), tasks(), transcript_repo or transcripts(),
		draft_store or audit_store, AuditRecorder(audit_store, CLOCK), CLOCK)
	return Drafts(audit_store, service)


def business_counts(store: InMemoryDraftStore) -> tuple[int, int, int]:
	"""(Draft, 版本, 防重复提交记录)。审计单独数：重放会增加审计，但不应增加这三类。"""
	return len(store.drafts()), len(store.draft_versions()), len(store.idempotency_records())


def audit_rows(store: InMemoryDraftStore) -> list[tuple[str, str, str | None, tuple[str, ...]]]:
	return [(event.request_id, event.outcome, event.error_code.value if event.error_code else None, event.resource_ids)
		for event in store.audit_events()]


class HookedUnit:
	"""把 find_idempotency_record 之后的一刻交给 after_find：用来让"另一个调用"恰好在这里先提交。其他操作原样转发。"""

	def __init__(self, inner: DraftUnitOfWork, after_find: Callable[[], None]) -> None:
		self._inner: DraftUnitOfWork = inner
		self._after_find: Callable[[], None] = after_find

	def __enter__(self) -> "HookedUnit":
		self._inner.__enter__()
		return self

	def __exit__(self, exc_type: type[BaseException] | None, exc_value: BaseException | None,
			traceback: TracebackType | None) -> None:
		self._inner.__exit__(exc_type, exc_value, traceback)

	def find_idempotency_record(self, scope: IdempotencyScope) -> IdempotencyRecord | None:
		found = self._inner.find_idempotency_record(scope)
		self._after_find()
		return found

	def __getattr__(self, name: str) -> object:
		return getattr(self._inner, name)


class HookedStore:
	"""只在第一次 begin 的 unit 上挂钩子（竞争只发生一次）；之后的 begin（例如读回已提交记录）不挂。"""

	def __init__(self, inner: DraftStore, after_find: Callable[[], None]) -> None:
		self._inner: DraftStore = inner
		self._after_find: Callable[[], None] | None = after_find

	def begin(self) -> DraftUnitOfWork:
		hook, self._after_find = self._after_find, None
		return self._inner.begin() if hook is None else HookedUnit(self._inner.begin(), hook)
