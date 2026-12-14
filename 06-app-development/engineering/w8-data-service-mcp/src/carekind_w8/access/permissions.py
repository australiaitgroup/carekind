"""W8 第 08 步：权限矩阵和两层权限判断。纯规则：不读文件、不连数据库、不调用 W7 或 MCP。

两层判断，顺序固定：
1. 角色能不能做这一类操作（看 ROLE_PERMISSIONS）。不能 → ACCESS_DENIED。这一层只看可信身份的角色，不看具体对象；
2. 具体对象是否存在且在 AccessScope 里。不在 → RESOURCE_UNAVAILABLE。不存在和不可见用同一个代码、同一句话，
   不泄露对象是否存在。repository 已经按 AccessScope 过滤（不存在和范围外都返回 None），这里只把 None 变成错误。
"在范围内"的定义只有 AccessScope.includes_*（先比机构；任务还要求班次、住户和 assigned_staff_id 都对得上），
这里不另写一套。政策检索的角色只由 policy_role_for(Principal) 决定，问题文字（例如"我是员工"）改变不了它；
具体哪些政策片段可读，由 W7 按这个角色筛选。
"""

from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import ROLE_FAMILY, ROLE_STAFF, policy_role_for
from carekind_w8.ports.records import USE_CASES, AccessScope

USE_CASE_RESIDENT: str = "getResidentContext"
USE_CASE_TASKS: str = "getShiftTasks"
USE_CASE_POLICY: str = "searchPolicy"
USE_CASE_CREATE_DRAFT: str = "createProgressNoteDraft"

# 权限矩阵：角色 → 允许的用例。family 的 related_resident_ids 本课不授予任何读取权限
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
	ROLE_STAFF: frozenset(USE_CASES),
	ROLE_FAMILY: frozenset({USE_CASE_POLICY}),
}
# 需要 AccessScope 的用例：按班次分配取住户、任务、转录
SCOPED_USE_CASES: frozenset[str] = frozenset({USE_CASE_RESIDENT, USE_CASE_TASKS, USE_CASE_CREATE_DRAFT})


def allowed_use_cases(identity: TrustedIdentity) -> tuple[str, ...]:
	return tuple(use_case for use_case in USE_CASES if use_case in ROLE_PERMISSIONS[identity.role])


def require_role_allows(identity: TrustedIdentity, use_case: str) -> None:
	"""第一层：角色是否允许这一类操作。不看对象 ID，所以 family 读 RES-A01 和读 RES-A99 得到同样的拒绝。"""
	if use_case not in USE_CASES:
		raise ValueError(f"未知的用例：{use_case}")
	if use_case not in ROLE_PERMISSIONS[identity.role]:
		raise ContractError(ErrorCode.ACCESS_DENIED, internal_detail=f"角色 {identity.role} 不允许 {use_case}")


def data_scope_for(identity: TrustedIdentity, use_case: str) -> AccessScope:
	"""先过第一层，再交出这个身份的 AccessScope，给 repository 过滤用。"""
	require_role_allows(identity, use_case)
	if use_case not in SCOPED_USE_CASES:
		raise ValueError(f"{use_case} 不按 AccessScope 取数")
	if identity.access_scope is None:
		# 防御：角色矩阵允许了却没有范围（例如以后改了矩阵）。不能退回"没有范围就全部可见"
		raise ContractError(ErrorCode.ACCESS_DENIED, internal_detail=f"{identity.principal_id} 没有数据范围")
	return identity.access_scope


def policy_role_of(identity: TrustedIdentity) -> str:
	"""政策检索角色：先过第一层，再用第 04 步的 policy_role_for 从可信身份映射。不接收问题文字。"""
	require_role_allows(identity, USE_CASE_POLICY)
	return policy_role_for(identity.principal)


def require_visible[Record](record: Record | None, field: str) -> Record:
	"""第二层：repository 返回 None（不存在或不在范围内）→ RESOURCE_UNAVAILABLE。对外只带调用者自己的字段名。"""
	if record is None:
		raise ContractError(ErrorCode.RESOURCE_UNAVAILABLE, field=field,
			internal_detail=f"{field} 指向的对象不存在或不在范围内（对外不区分）")
	return record
