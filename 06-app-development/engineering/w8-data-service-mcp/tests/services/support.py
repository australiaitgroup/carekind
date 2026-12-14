"""第 09 步测试设施：用内存实现和固定时钟组装三个 service。

审计写进 InMemoryDraftStore（它同时是 AuditPort 和 DraftStore），所以测试还能确认只读服务没有产生 Draft、版本或幂等记录。
政策检索用 PreparedPolicySearch（按问题原文查表的替身），不是真实向量检索；真实 W7 冒烟测试单独在 test_w7_smoke.py。
"""

from dataclasses import dataclass, field

from carekind_w8.access.audit import AuditRecorder
from carekind_w8.domain.models import PolicySearchResult, SearchPolicyInput
from carekind_w8.ports.interfaces import PolicySearchPort, ResidentRepository, TaskRepository
from carekind_w8.services.policy_search import PolicySearchService
from carekind_w8.services.resident_context import ResidentContextService
from carekind_w8.services.shift_tasks import ShiftTasksService
from tests.access.support import CLOCK, residents, tasks
from tests.contracts.seed import FAMILY_VISITING_HITS, POLICY_AS_OF, POLICY_INDEX, POLICY_QUESTION
from tests.fakes.memory_reading import PreparedPolicySearch
from tests.fakes.memory_writing import InMemoryDraftStore

STAFF_QUESTION: str = "员工在哪里查看排班？"
# family 和 staff 各准备一份结果，问题文字决定不了用哪一份：只有传入的 policy_role 能
PREPARED: dict[tuple[str, str], tuple] = {
	("family", POLICY_QUESTION): FAMILY_VISITING_HITS,
	("staff", POLICY_QUESTION): FAMILY_VISITING_HITS[:2],
}
POLICY_REQUEST: dict[str, object] = {"question": POLICY_QUESTION, "as_of": POLICY_AS_OF.isoformat(), "top_k": 3}


@dataclass
class RecordingPolicySearch:
	"""记录每次传进检索接口的角色和问题，再交给 PreparedPolicySearch。"""

	inner: PolicySearchPort
	calls: list[tuple[str, str]] = field(default_factory=list)

	def search(self, query: SearchPolicyInput, policy_role: str) -> PolicySearchResult:
		self.calls.append((policy_role, query.question))
		return self.inner.search(query, policy_role)


@dataclass
class Services:
	store: InMemoryDraftStore
	residents: ResidentContextService
	tasks: ShiftTasksService
	policy: PolicySearchService
	search: RecordingPolicySearch


def build_services(*, store: InMemoryDraftStore | None = None, resident_repo: ResidentRepository | None = None,
		task_repo: TaskRepository | None = None, policy_unavailable: bool = False) -> Services:
	audit_store = store or InMemoryDraftStore()
	recorder = AuditRecorder(audit_store, CLOCK)
	search = RecordingPolicySearch(PreparedPolicySearch(PREPARED, POLICY_INDEX, unavailable=policy_unavailable))
	return Services(audit_store, ResidentContextService(resident_repo or residents(), recorder),
		ShiftTasksService(task_repo or tasks(), recorder), PolicySearchService(search, recorder), search)


def audit_rows(services: Services) -> list[tuple[str, str, str | None, tuple[str, ...]]]:
	"""(request_id, outcome, error_code, resource_ids)，方便一次比较。"""
	return [(event.request_id, event.outcome, event.error_code.value if event.error_code else None, event.resource_ids)
		for event in services.store.audit_events()]


def no_business_writes(services: Services) -> bool:
	store = services.store
	return store.drafts() == () and store.draft_versions() == () and store.idempotency_records() == ()
