"""W8 第 09、10 步：组装入口。只在这里创建具体的 JSON、SQLite、W7 对象，再注入 service。

- 身份和 JSON repository 用同一个 JsonFixtureStore：身份、范围、住户和任务来自同一份固定快照（第 06 步）；
- principal_id 只能由调用组装入口的受控程序给出（演示的 --principal），这是本地教学身份注入，不是登录；
- 审计写进调用方给出的 SQLite 文件：没有就新建，已有就继续追加（不清空、不覆盖）；
- W7PolicySearch 只在第一次搜政策时才读索引、加载模型（第 07 步），只读住户和任务不会加载模型；
- 第 10 步的创建 Draft 会话不创建 W7 对象：创建草稿用不到政策检索，也就不会加载模型；
  同一个 SqliteDraftStore 既是 DraftStore（Draft 事务）又是 AuditPort（独立审计）。
service 自己不导入这里，也不导入 adapters。
"""

from dataclasses import dataclass
from pathlib import Path

from carekind_w8.access.audit import AuditRecorder
from carekind_w8.access.identity import TrustedIdentity, build_trusted_identity
from carekind_w8.adapters.json_fixtures import (
	JsonFixtureStore,
	JsonPersonnelSource,
	JsonResidentRepository,
	JsonTaskRepository,
	JsonTranscriptRepository,
)
from carekind_w8.adapters.sqlite_store import SqliteDraftStore, create_database
from carekind_w8.adapters.system_clock import SystemClock
from carekind_w8.adapters.w7_policy import W7PolicySearch
from carekind_w8.ports.interfaces import AuditPort, Clock, PolicySearchPort
from carekind_w8.services.create_draft import CreateDraftService
from carekind_w8.services.policy_search import PolicySearchService
from carekind_w8.services.resident_context import ResidentContextService
from carekind_w8.services.shift_tasks import ShiftTasksService


@dataclass(frozen=True)
class ReadServices:
	residents: ResidentContextService
	tasks: ShiftTasksService
	policy: PolicySearchService


@dataclass(frozen=True)
class ReadSession:
	"""受控入口组装好的一次会话：可信身份 + 三个 service。"""

	identity: TrustedIdentity
	services: ReadServices


def open_audit_store(database: Path) -> SqliteDraftStore:
	"""没有就新建并建表；已有就打开（require_schema 会核对表结构），继续追加。"""
	if not database.exists():
		database.parent.mkdir(parents=True, exist_ok=True)
		create_database(database)
	return SqliteDraftStore(database)


def build_read_session(principal_id: str, audit: AuditPort, *, fixtures: JsonFixtureStore | None = None,
		policy_search: PolicySearchPort | None = None, clock: Clock | None = None) -> ReadSession:
	"""身份建立失败抛 IdentityConfigError（受控入口错误，第 08 步）；快照读不出来抛 DataAccessError。"""
	store = fixtures or JsonFixtureStore()
	identity = build_trusted_identity(principal_id, JsonPersonnelSource(store).load_personnel())
	recorder = AuditRecorder(audit, clock or SystemClock())
	services = ReadServices(
		ResidentContextService(JsonResidentRepository(store), recorder),
		ShiftTasksService(JsonTaskRepository(store), recorder),
		PolicySearchService(policy_search or W7PolicySearch(), recorder),
	)
	return ReadSession(identity, services)


@dataclass(frozen=True)
class DraftSession:
	"""第 10 步：受控入口组装好的创建 Draft 会话：可信身份 + CreateDraftService。"""

	identity: TrustedIdentity
	service: CreateDraftService


def build_draft_session(principal_id: str, store: SqliteDraftStore, *, fixtures: JsonFixtureStore | None = None,
		clock: Clock | None = None) -> DraftSession:
	"""身份和住户、任务、转录共用一个 JsonFixtureStore（同一份固定快照）；Draft 时间和审计时间用同一个 Clock。"""
	snapshot = fixtures or JsonFixtureStore()
	identity = build_trusted_identity(principal_id, JsonPersonnelSource(snapshot).load_personnel())
	shared_clock = clock or SystemClock()
	service = CreateDraftService(JsonResidentRepository(snapshot), JsonTaskRepository(snapshot),
		JsonTranscriptRepository(snapshot), store, AuditRecorder(store, shared_clock), shared_clock)
	return DraftSession(identity, service)
