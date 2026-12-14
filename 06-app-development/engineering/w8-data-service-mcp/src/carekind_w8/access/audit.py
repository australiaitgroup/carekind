"""W8 第 08 步：统一的审计规则，供第 09、10 步的 service 复用。复用第 05 步的 AuditEvent、AuditPort、Clock。

每条审计记录：谁（principal_id、organisation_id）、做什么（use_case）、request_id、资源编号或来源引用（只有 ID）、
时间（Clock.now()）、结果（allowed / denied / failed）和原因代码（error_code）。
不记录转录正文、政策全文、住户资料、密钥或完整请求。

outcome 的含义：
- allowed：操作**已经执行**。读取：资料已经取到、即将返回（审计在返回之前写）；创建 Draft：Draft 已经和这条审计
  在同一个 DraftUnitOfWork 里提交。权限检查通过本身不写 allowed，不能提前写一条成功审计"预告"后面会成功；
- denied：业务规则拒绝（ACCESS_DENIED、RESOURCE_UNAVAILABLE、INVALID_ARGUMENT、VERSION_CONFLICT、
  CONFIRMATION_REQUIRED、IDEMPOTENCY_CONFLICT）；
- failed：依赖故障（DEPENDENCY_UNAVAILABLE）。
denied / failed 一律经独立的 AuditPort 写；创建 Draft 时要先结束（回滚）草稿事务，再写拒绝或失败审计。

审计写不进去时（AuditPort 抛 DataAccessError）：对外一律 DEPENDENCY_UNAVAILABLE，不返回受保护资料，不继续写业务数据。
原操作本来就被拒绝时，对外也是 DEPENDENCY_UNAVAILABLE（审计是必需步骤，它失败了这次调用就不算正常完成）；
原来的错误代码和内部原因保留在 internal_detail 里，审计错误挂在 __cause__ 上，不静默丢掉任何一个。
"""

from collections.abc import Callable, Sequence

from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.access.permissions import data_scope_for, require_visible
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.ports.interfaces import AuditPort, Clock, DraftUnitOfWork
from carekind_w8.ports.records import AccessScope, AuditEvent, AuditOutcome, DataAccessError


# 重放审计的 resource_ids 末尾标记（第 10 步）：创建审计是 (draft_id, transcript_id)，重放是 (draft_id, transcript_id, 这个标记)
REPLAY_MARK: str = "idempotent-replay"


def outcome_for(code: ErrorCode) -> AuditOutcome:
	return "failed" if code is ErrorCode.DEPENDENCY_UNAVAILABLE else "denied"


def dependency_unavailable(error: DataAccessError) -> ContractError:
	"""存储、检索或审计故障 → DEPENDENCY_UNAVAILABLE。内部只留操作名和原因类别。"""
	return ContractError(ErrorCode.DEPENDENCY_UNAVAILABLE, internal_detail=f"{error.operation}：{error.cause_category}")


class AuditRecorder:
	"""把一次调用的结果写成 AuditEvent。时间只来自 Clock，测试里用固定时钟。"""

	def __init__(self, port: AuditPort, clock: Clock) -> None:
		self._port: AuditPort = port
		self._clock: Clock = clock

	def event(self, identity: TrustedIdentity, use_case: str, request_id: str, resource_ids: Sequence[str],
			error_code: ErrorCode | None) -> AuditEvent:
		outcome: AuditOutcome = "allowed" if error_code is None else outcome_for(error_code)
		return AuditEvent(request_id, self._clock.now(), identity.organisation_id, identity.principal_id, use_case,
			outcome, error_code, tuple(resource_ids))

	def record_allowed_read(self, identity: TrustedIdentity, use_case: str, request_id: str,
			resource_ids: Sequence[str]) -> None:
		"""读取已经执行、资料即将返回时调用。写不进去 → 抛 DEPENDENCY_UNAVAILABLE，调用方不能再返回资料。"""
		try:
			self._port.record(self.event(identity, use_case, request_id, resource_ids, None))
		except DataAccessError as error:
			raise dependency_unavailable(error) from error

	def reject(self, identity: TrustedIdentity, use_case: str, request_id: str, resource_ids: Sequence[str],
			error: ContractError) -> ContractError:
		"""记录 denied / failed，返回调用方应该抛出的错误（成功记录时就是原错误）。"""
		try:
			self._port.record(self.event(identity, use_case, request_id, resource_ids, error.code))
		except DataAccessError as audit_error:
			combined = ContractError(ErrorCode.DEPENDENCY_UNAVAILABLE, internal_detail=(
				f"审计写入失败（{audit_error.operation}：{audit_error.cause_category}）；"
				f"原操作结果 {error.code.value}（{error.internal_detail or '无内部说明'}）"))
			combined.__cause__ = audit_error
			return combined
		return error

	def draft_success_event(self, identity: TrustedIdentity, request_id: str, draft_id: str,
			transcript_id: str) -> AuditEvent:
		"""创建 Draft 的成功审计：只能交给 DraftUnitOfWork.add_success_audit，和 Draft 一起提交，不经 AuditPort。"""
		return self.event(identity, "createProgressNoteDraft", request_id, (draft_id, transcript_id), None)

	def record_draft_replay(self, identity: TrustedIdentity, request_id: str, draft_id: str, transcript_id: str) -> None:
		"""第 10 步：同 key 同请求的重放。本次调用确实执行了（返回第一次的结果），所以记 allowed；
		resource_ids 末尾加 REPLAY_MARK，和创建时那条 (draft_id, transcript_id) 区分开：这不是第二次创建。
		经独立 AuditPort 写（草稿事务已经结束，本次没有新的 Draft 要一起提交）；写不进去 → DEPENDENCY_UNAVAILABLE，
		已提交的 Draft 不受影响。"""
		try:
			self._port.record(self.event(identity, "createProgressNoteDraft", request_id,
				(draft_id, transcript_id, REPLAY_MARK), None))
		except DataAccessError as error:
			raise dependency_unavailable(error) from error


def run_audited[Result](recorder: AuditRecorder, identity: TrustedIdentity, use_case: str, request_id: str,
		operation: Callable[[list[str]], Result]) -> Result:
	"""只读操作的审计边界（第 09 步从 run_audited_read 抽出）：一次调用恰好写一条审计。

	operation 做完整的一次调用（输入解析、角色、取数、可见性、整理结果），边做边把已知的资源 ID 追加进
	传给它的列表（例如解析出 resident_id 后、取到任务后）；审计里只记这些 ID。为什么不在调用前给定 ID：
	输入解析也要在边界之内（非法请求同样记 denied），解析之前还不知道请求的是哪个对象。
	operation 抛 ContractError → denied（DEPENDENCY_UNAVAILABLE 为 failed）；抛 DataAccessError → failed；
	正常返回（包括空列表、空检索结果）→ allowed，写在返回之前；写不进去就抛 DEPENDENCY_UNAVAILABLE，结果不离开这个函数。
	"""
	resource_ids: list[str] = []
	try:
		result = operation(resource_ids)
	# 不写 "from error"：reject 在审计失败时已把审计错误挂在 __cause__；原错误由 Python 自动挂在 __context__
	except ContractError as error:
		raise recorder.reject(identity, use_case, request_id, resource_ids, error)
	except DataAccessError as error:
		raise recorder.reject(identity, use_case, request_id, resource_ids, dependency_unavailable(error))
	recorder.record_allowed_read(identity, use_case, request_id, resource_ids)
	return result


def run_audited_read[Result](recorder: AuditRecorder, identity: TrustedIdentity, use_case: str, request_id: str,
		resource_ids: Sequence[str], field: str, read: Callable[[AccessScope], Result | None]) -> Result:
	"""读取类操作的固定流程：角色 → 范围 → 读取 → 可见性 → 审计 → 返回（第 08 步的写法，行为不变）。

	read 收到的是可信身份的 AccessScope；返回 None 表示不存在或不可见。任何拒绝或故障都先写审计再抛错。
	allowed 审计写在返回资料之前；写不进去就抛 DEPENDENCY_UNAVAILABLE，资料不离开这个函数。
	"""
	def operation(audited_ids: list[str]) -> Result:
		audited_ids.extend(resource_ids)
		return require_visible(read(data_scope_for(identity, use_case)), field)

	return run_audited(recorder, identity, use_case, request_id, operation)


def abandon_draft_and_reject(unit: DraftUnitOfWork, recorder: AuditRecorder, identity: TrustedIdentity,
		request_id: str, resource_ids: Sequence[str], error: ContractError) -> ContractError:
	"""创建 Draft 中途被拒绝或失败：先回滚草稿事务（暂存的 Draft、版本、幂等记录、成功审计全部丢弃），
	再经独立 AuditPort 写 denied / failed。返回调用方应该抛出的错误。"""
	unit.rollback()
	return recorder.reject(identity, "createProgressNoteDraft", request_id, resource_ids, error)
