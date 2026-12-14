"""createProgressNoteDraft：根据一份已确认的转录版本，创建一份待人工审核的本地教学 Draft（第 04 步 contracts.md §6）。

检查顺序沿用契约：
1. 输入校验（INVALID_ARGUMENT）→ 2. 角色（family → ACCESS_DENIED）
→ 3. 防重复提交：只在 机构 + 主体 + 用例 + key 的作用域里查；同指纹 → 返回第一次的结果（is_replay=true），
	不同指纹 → IDEMPOTENCY_CONFLICT。重放判断在重新读取来源之前（契约 D3：同 key 不同内容不再去看新来源）
→ 4–6. 按可信 AccessScope 重新读取住户、任务、转录，交给 check_draft_sources：可见 → 关联 → 版本 → 当前版本已确认
→ 7. 固定模板生成正文（draft_body.py）→ Draft、版本 1、防重复提交记录、成功审计放进同一个 DraftUnitOfWork 一起提交。

审计：成功审计随草稿事务提交（draft_success_event + add_success_audit），不经只读 service 的 run_audited；
拒绝 / 失败先结束草稿事务（abandon_draft_and_reject 先 rollback），再经独立 AuditPort 写；重放写一条带标记的 allowed。
两个调用同时提交同一个 key：由存储的唯一约束兜底，commit 抛 IdempotencyKeyTaken 时本次事务已整体撤销；
用一个新的 unit of work 读回已提交的记录再比较指纹，只读一次，不递归重试。
只创建待审核草稿：不确认、不发布、不改任务或转录。"当前版本"来自固定快照，不解决生产环境实时修改转录的并发问题。
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace

from carekind_w8.access.audit import AuditRecorder, abandon_draft_and_reject, dependency_unavailable
from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.access.permissions import USE_CASE_CREATE_DRAFT, data_scope_for
from carekind_w8.access.source_checks import check_draft_sources
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import (
	DRAFT_STATUS,
	FIRST_DRAFT_VERSION,
	CreateProgressNoteDraftInput,
	ProgressNoteDraftCreated,
	TranscriptSourceRef,
	parse_create_progress_note_draft_input,
)
from carekind_w8.ports.interfaces import (
	Clock,
	DraftStore,
	DraftUnitOfWork,
	ResidentRepository,
	TaskRepository,
	TranscriptRepository,
)
from carekind_w8.ports.records import (
	AccessScope,
	DataAccessError,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyKeyTaken,
	IdempotencyRecord,
	IdempotencyScope,
)
from carekind_w8.services.draft_body import render_draft_body


@dataclass(frozen=True)
class Attempt:
	"""草稿事务结束后的两种结果：本次新建了（created），或者这个 key 已有记录（existing，待比较指纹）。"""

	created: ProgressNoteDraftCreated | None
	existing: IdempotencyRecord | None


def idempotency_conflict(key_scope: IdempotencyScope) -> ContractError:
	return ContractError(ErrorCode.IDEMPOTENCY_CONFLICT, field="idempotency_key",
		internal_detail=f"{key_scope.principal_id} 的 key 已用于另一组来源")


class CreateDraftService:
	def __init__(self, residents: ResidentRepository, tasks: TaskRepository, transcripts: TranscriptRepository,
			drafts: DraftStore, audit: AuditRecorder, clock: Clock) -> None:
		self._residents: ResidentRepository = residents
		self._tasks: TaskRepository = tasks
		self._transcripts: TranscriptRepository = transcripts
		self._drafts: DraftStore = drafts
		self._audit: AuditRecorder = audit
		self._clock: Clock = clock

	def create_progress_note_draft(self, identity: TrustedIdentity, request_id: str,
			request: object) -> ProgressNoteDraftCreated:
		"""成功返回 ProgressNoteDraftCreated（新建 is_replay=false，重放 true）；失败抛 ContractError（审计已写）。"""
		audited: list[str] = []
		try:
			query = parse_create_progress_note_draft_input(request)
			audited.extend((query.resident_id, query.task_id, query.transcript_id))
			scope = data_scope_for(identity, USE_CASE_CREATE_DRAFT)
		except ContractError as error:
			raise self._audit.reject(identity, USE_CASE_CREATE_DRAFT, request_id, audited, error)
		key_scope = IdempotencyScope(identity.organisation_id, identity.principal_id, USE_CASE_CREATE_DRAFT,
			query.idempotency_key)
		attempt = self._attempt(identity, request_id, query, scope, key_scope, audited)
		if attempt.created is not None:
			return attempt.created
		return self._answer_existing(identity, request_id, query, attempt.existing, audited)

	def _attempt(self, identity: TrustedIdentity, request_id: str, query: CreateProgressNoteDraftInput,
			scope: AccessScope, key_scope: IdempotencyScope, audited: Sequence[str]) -> Attempt:
		try:
			with self._drafts.begin() as unit:
				try:
					return self._create_in(unit, identity, request_id, query, scope, key_scope)
				except ContractError as error:
					raise abandon_draft_and_reject(unit, self._audit, identity, request_id, audited, error)
				except DataAccessError as error:
					raise abandon_draft_and_reject(unit, self._audit, identity, request_id, audited,
						dependency_unavailable(error))
		except IdempotencyKeyTaken:
			# 另一个调用先提交了同一个 key：本次 commit 已整体撤销、事务已结束；在新的读取边界里取回那条记录
			return Attempt(None, self._reread_taken_key(identity, request_id, key_scope, audited))

	def _create_in(self, unit: DraftUnitOfWork, identity: TrustedIdentity, request_id: str,
			query: CreateProgressNoteDraftInput, scope: AccessScope, key_scope: IdempotencyScope) -> Attempt:
		existing = unit.find_idempotency_record(key_scope)
		if existing is not None:
			# 同 key 已有记录：不读来源、不写任何东西，结束事务后再比较指纹
			unit.rollback()
			return Attempt(None, existing)
		transcript = self._transcripts.get_transcript(query.transcript_id, scope)
		source = check_draft_sources(query, self._residents.get_resident(query.resident_id, scope),
			self._tasks.get_task(query.task_id, scope), transcript)
		# 正文和来源版本来自同一份通过检查的 transcript 记录
		body = render_draft_body(transcript, source)
		created = self._stage(unit, identity, request_id, query, key_scope, source, body)
		unit.commit()
		return Attempt(created, None)

	def _stage(self, unit: DraftUnitOfWork, identity: TrustedIdentity, request_id: str,
			query: CreateProgressNoteDraftInput, key_scope: IdempotencyScope, source: TranscriptSourceRef,
			body: str) -> ProgressNoteDraftCreated:
		"""四类写入只暂存；unit.commit() 时一起提交。status、review_required、版本 1 固定，不设审核人。"""
		now = self._clock.now()
		draft_id = unit.next_draft_id()
		created = ProgressNoteDraftCreated(draft_id, FIRST_DRAFT_VERSION, DRAFT_STATUS, True, source,
			identity.principal_id, now, False)
		unit.add_draft(DraftRecord(draft_id, identity.organisation_id, source, DRAFT_STATUS, True, FIRST_DRAFT_VERSION,
			identity.principal_id, now))
		unit.add_draft_version(DraftVersionRecord(draft_id, FIRST_DRAFT_VERSION, body, identity.principal_id, now))
		unit.add_idempotency_record(IdempotencyRecord(key_scope, query.request_fingerprint(), created))
		unit.add_success_audit(self._audit.draft_success_event(identity, request_id, draft_id, source.transcript_id))
		return created

	def _reread_taken_key(self, identity: TrustedIdentity, request_id: str, key_scope: IdempotencyScope,
			audited: Sequence[str]) -> IdempotencyRecord:
		"""只读一次，不再尝试创建。读不到（理论上不该发生）也按存储故障处理，不当成"可以再建一份"。"""
		try:
			with self._drafts.begin() as fresh:
				record = fresh.find_idempotency_record(key_scope)
				fresh.rollback()
		except DataAccessError as error:
			raise self._audit.reject(identity, USE_CASE_CREATE_DRAFT, request_id, audited, dependency_unavailable(error))
		if record is None:
			missing = DataAccessError("find_idempotency_record", "提交时 key 已被占用，但读不到那条记录")
			raise self._audit.reject(identity, USE_CASE_CREATE_DRAFT, request_id, audited, dependency_unavailable(missing))
		return record

	def _answer_existing(self, identity: TrustedIdentity, request_id: str, query: CreateProgressNoteDraftInput,
			existing: IdempotencyRecord, audited: Sequence[str]) -> ProgressNoteDraftCreated:
		"""草稿事务已经结束。同指纹 → 第一次的结果，只把 is_replay 改成 true；不同指纹 → IDEMPOTENCY_CONFLICT。"""
		if existing.request_fingerprint != query.request_fingerprint():
			raise self._audit.reject(identity, USE_CASE_CREATE_DRAFT, request_id, audited,
				idempotency_conflict(existing.scope))
		first = existing.result
		self._audit.record_draft_replay(identity, request_id, first.draft_id, first.source.transcript_id)
		return replace(first, is_replay=True)
