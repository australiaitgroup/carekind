"""W8 第 08 步：从受控入口指定的 principal_id 建立可信身份（Principal）和数据范围（AccessScope）。

谁来指定 principal_id：本课只有受控入口——老师的启动参数或受控配置（例如 cli/access_demo.py 的 --principal）。
普通业务请求不能提交 principal_id、role、organisation_id 或范围（第 04 步 check_request_fields 已拒绝这些字段）。
这是本地教学用的可信身份注入，不是登录认证，也不是生产身份系统。

计算规则（全部来自同一份快照的 PersonnelFacts，不读文件）：
- role、organisation_id 取自 principals.json，不能由请求决定；
- staff 的范围 = principals.assigned_shift_ids 里每个班次，在 shifts.json 该班次 assignments 里分给本人的住户；
  两边必须互相对应（班次存在、属于本人机构、有且只有一条本人的分配；shifts.json 也不能多出本人的其他班次），
  分配的住户必须存在且属于同一机构。同机构不等于被分配：只用明确分配给本人的住户；
- family 没有 AccessScope；related_resident_ids 只核对存在和机构，本课不授予任何读取权限。
任何一处对不上都抛 IdentityConfigError：入口失败，不给默认权限，也不"尽量算出一部分"。
本模块只用标准库、carekind_w8.domain 和 carekind_w8.ports，不导入 SQLite、MCP、W7 或文件读取代码。
"""

from dataclasses import dataclass

from carekind_w8.domain.errors import ContractError
from carekind_w8.domain.models import (
	ROLE_FAMILY,
	ROLE_STAFF,
	InvalidPrincipalError,
	Principal,
	Scope,
	ShiftAssignmentScope,
	require_id,
)
from carekind_w8.ports.records import AccessScope, PersonnelFacts, PrincipalRecord


class IdentityConfigError(Exception):
	"""受控入口指定的身份无法建立。属于入口配置或数据关联错误，不是调用者的参数错误。

	说明只写文件、记录 ID、字段和原因，不写人员资料或住户资料。
	"""


@dataclass(frozen=True)
class TrustedIdentity:
	"""可信入口建立好的身份：Principal、它的数据范围，以及算出它的数据快照。"""

	principal: Principal
	display_name: str
	# staff 才有；family 为 None（family 不能读取住户、任务或创建 Draft）
	access_scope: AccessScope | None
	source_id: str

	@property
	def principal_id(self) -> str:
		return self.principal.principal_id

	@property
	def role(self) -> str:
		return self.principal.role

	@property
	def organisation_id(self) -> str:
		return self.principal.scope.organisation_id


def build_trusted_identity(principal_id: str, facts: PersonnelFacts) -> TrustedIdentity:
	"""principal_id 只能来自受控入口。成功时返回身份和范围；任何不一致都抛 IdentityConfigError。"""
	try:
		require_id(principal_id, "principal_id")
	except ContractError:
		raise IdentityConfigError("受控配置里的 principal_id 格式不对") from None
	record = facts.principals.get(principal_id)
	if record is None:
		raise IdentityConfigError(f"principals.json 里没有 {principal_id}：身份不存在，不给任何默认权限")
	if record.role == ROLE_STAFF:
		assignments = staff_assignments(record, facts)
		scope = Scope(record.organisation_id, shift_assignments=assignments)
		access_scope: AccessScope | None = AccessScope(record.organisation_id, principal_id, assignments)
	elif record.role == ROLE_FAMILY:
		check_related_residents(record, facts)
		scope = Scope(record.organisation_id, related_resident_ids=record.related_resident_ids)
		access_scope = None
	else:
		raise IdentityConfigError(f"principals.json · {principal_id} · role：不是 staff / family")
	try:
		principal = Principal(principal_id, record.role, scope)
	except InvalidPrincipalError as error:
		raise IdentityConfigError(f"principals.json · {principal_id}：{error}") from None
	return TrustedIdentity(principal, record.display_name, access_scope, facts.source_id)


def staff_assignments(record: PrincipalRecord, facts: PersonnelFacts) -> tuple[ShiftAssignmentScope, ...]:
	"""按 principals.assigned_shift_ids 的顺序，取出 shifts.json 里分给本人的住户。两份文件必须互相对应。"""
	where = f"principals.json · {record.principal_id} · assigned_shift_ids"
	if len(set(record.assigned_shift_ids)) != len(record.assigned_shift_ids):
		raise IdentityConfigError(f"{where}：班次重复")
	own = [item for item in facts.shift_assignments if item.staff_id == record.principal_id]
	extra = sorted({item.shift_id for item in own} - set(record.assigned_shift_ids))
	if extra:
		raise IdentityConfigError(f"shifts.json · {', '.join(extra)} · assignments：给 {record.principal_id} 分配了住户，"
			f"但 {where} 没有这个班次")
	scopes: list[ShiftAssignmentScope] = []
	for shift_id in record.assigned_shift_ids:
		shift = facts.shifts.get(shift_id)
		if shift is None:
			raise IdentityConfigError(f"{where}：班次 {shift_id} 不存在")
		if shift.organisation_id != record.organisation_id:
			raise IdentityConfigError(f"{where}：班次 {shift_id} 不属于 {record.organisation_id}")
		entries = [item for item in own if item.shift_id == shift_id]
		if len(entries) != 1:
			raise IdentityConfigError(f"shifts.json · {shift_id} · assignments：没有给 {record.principal_id} 分配住户")
		check_residents(entries[0].resident_ids, record.organisation_id, facts, f"shifts.json · {shift_id} · assignments")
		scopes.append(ShiftAssignmentScope(shift_id, entries[0].resident_ids))
	return tuple(scopes)


def check_related_residents(record: PrincipalRecord, facts: PersonnelFacts) -> None:
	# 只核对数据关联；本课 related_resident_ids 不授予任何权限
	check_residents(record.related_resident_ids, record.organisation_id, facts,
		f"principals.json · {record.principal_id} · related_resident_ids")


def check_residents(resident_ids: tuple[str, ...], organisation_id: str, facts: PersonnelFacts, where: str) -> None:
	if len(set(resident_ids)) != len(resident_ids):
		raise IdentityConfigError(f"{where}：住户重复")
	for resident_id in resident_ids:
		resident = facts.residents.get(resident_id)
		if resident is None:
			raise IdentityConfigError(f"{where}：住户 {resident_id} 不存在")
		if resident.organisation_id != organisation_id:
			raise IdentityConfigError(f"{where}：住户 {resident_id} 不属于 {organisation_id}")
