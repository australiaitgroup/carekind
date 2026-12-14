"""searchPolicy：按问题检索政策片段和出处，不生成最终回答（第 04 步 contracts.md §5）。"""

from carekind_w8.access.audit import AuditRecorder, run_audited
from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.access.permissions import USE_CASE_POLICY, policy_role_of
from carekind_w8.domain.models import PolicySearchResult, parse_search_policy_input
from carekind_w8.ports.interfaces import PolicySearchPort
from carekind_w8.ports.records import DataAccessError


class PolicySearchService:
	"""family 和 staff 都能搜；不走 AccessScope（政策不按住户分配），角色只由可信身份映射。"""

	def __init__(self, search: PolicySearchPort, audit: AuditRecorder) -> None:
		self._search: PolicySearchPort = search
		self._audit: AuditRecorder = audit

	def search_policy(self, identity: TrustedIdentity, request_id: str, request: object) -> PolicySearchResult:
		"""输入 → 角色（policy_role_of）→ 检索 → 审计 → 返回。hits 为空是成功结果。

		审计只记返回片段的 chunk_id（出处编号）：不记问题原文、片段正文、没返回的块或 W7 的内部筛选过程。
		"""
		def operation(audited_ids: list[str]) -> PolicySearchResult:
			query = parse_search_policy_input(request)
			policy_role = policy_role_of(identity)
			result = self._search.search(query, policy_role)
			if result.policy_role != policy_role:
				# 检索实现回显的角色和传进去的不一样：不能把它的结果当成本人能看的片段
				raise DataAccessError("search", "检索结果的角色与传入的角色不一致")
			audited_ids.extend(hit.source.chunk_id for hit in result.hits)
			return result

		return run_audited(self._audit, identity, USE_CASE_POLICY, request_id, operation)
