"""getResidentContext：员工读取一位住户的日常上下文（第 04 步 contracts.md §3）。"""

from carekind_w8.access.audit import AuditRecorder, run_audited
from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.access.permissions import USE_CASE_RESIDENT, data_scope_for, require_visible
from carekind_w8.domain.models import ResidentContext, parse_get_resident_context_input
from carekind_w8.ports.interfaces import ResidentRepository
from carekind_w8.ports.records import ResidentRecord


def to_resident_context(record: ResidentRecord) -> ResidentContext:
	"""只取约定的 4 个字段；organisation_id 等底层字段不出 service。"""
	return ResidentContext(record.resident_id, record.display_name, record.room, record.daily_preferences)


class ResidentContextService:
	def __init__(self, residents: ResidentRepository, audit: AuditRecorder) -> None:
		self._residents: ResidentRepository = residents
		self._audit: AuditRecorder = audit

	def get_resident_context(self, identity: TrustedIdentity, request_id: str, request: object) -> ResidentContext:
		"""输入 → 角色和范围 → 取数 → 可见 → 整理 → 审计 → 返回。失败抛 ContractError（已写审计）。"""
		def operation(audited_ids: list[str]) -> ResidentContext:
			query = parse_get_resident_context_input(request)
			audited_ids.append(query.resident_id)
			scope = data_scope_for(identity, USE_CASE_RESIDENT)
			record = require_visible(self._residents.get_resident(query.resident_id, scope), "resident_id")
			return to_resident_context(record)

		return run_audited(self._audit, identity, USE_CASE_RESIDENT, request_id, operation)
