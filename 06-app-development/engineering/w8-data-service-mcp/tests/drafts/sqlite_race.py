"""真实 SQLite 的竞争设施：每个参与者用自己的 SqliteDraftStore（自己的连接），查完 key 后在 barrier 等齐，再各自提交。

线程版和进程版共用 racer_service。进程版的入口 race_in_process 必须是模块级函数，spawn 出的子进程才能导入。
只用于测试；service 和 adapters 里没有任何为竞争准备的开关。
"""

import multiprocessing
from collections.abc import Callable
from pathlib import Path
from threading import BrokenBarrierError

from carekind_w8.access.audit import AuditRecorder
from carekind_w8.adapters.json_fixtures import (
	JsonFixtureStore,
	JsonResidentRepository,
	JsonTaskRepository,
	JsonTranscriptRepository,
)
from carekind_w8.adapters.sqlite_store import SqliteDraftStore
from carekind_w8.domain.errors import ContractError
from carekind_w8.services.create_draft import CreateDraftService
from carekind_w8.wiring import build_draft_session
from tests.access.support import CLOCK
from tests.drafts.support import HookedStore

BARRIER_TIMEOUT_SECONDS: float = 20.0


def racer_service(database: Path, snapshot: JsonFixtureStore, wait: Callable[[], object]) -> CreateDraftService:
	"""和 build_draft_session 一样的真实 JSON + SQLite 组装，只是草稿事务外面包了"查完 key 先等齐"的钩子。"""
	store = SqliteDraftStore(database)
	return CreateDraftService(JsonResidentRepository(snapshot), JsonTaskRepository(snapshot),
		JsonTranscriptRepository(snapshot), HookedStore(store, wait), AuditRecorder(store, CLOCK), CLOCK)


def run_racer(database: Path, principal_id: str, request: dict[str, object], request_id: str,
		wait: Callable[[], object], fixtures: Path | None = None) -> tuple[str, str, bool]:
	"""返回 ("ok", draft_id, is_replay) 或 ("error", 错误代码, False)。fixtures 默认是正式 fixtures/（只读）。"""
	snapshot = JsonFixtureStore(fixtures)
	identity = build_draft_session(principal_id, SqliteDraftStore(database), fixtures=snapshot, clock=CLOCK).identity
	try:
		created = racer_service(database, snapshot, wait).create_progress_note_draft(identity, request_id, request)
	except ContractError as error:
		return ("error", error.code.value, False)
	return ("ok", created.draft_id, created.is_replay)


def race_in_process(database: str, principal_id: str, request: dict[str, object], request_id: str,
		barrier: object, results: object) -> None:
	def wait() -> None:
		try:
			barrier.wait(BARRIER_TIMEOUT_SECONDS)
		except BrokenBarrierError as error:
			raise RuntimeError("另一个进程没有按时到达 barrier") from error
	results.put((request_id, run_racer(Path(database), principal_id, request, request_id, wait)))


def race_processes(database: Path, calls: list[tuple[str, dict[str, object], str]]) -> dict[str, tuple[str, str, bool]]:
	"""calls 每项 (principal_id, request, request_id)；两个 spawn 子进程各自查 key、等齐、提交。"""
	context = multiprocessing.get_context("spawn")
	barrier, results = context.Barrier(len(calls)), context.Queue()
	processes = [context.Process(target=race_in_process, args=(str(database), principal_id, request, request_id,
		barrier, results)) for principal_id, request, request_id in calls]
	for process in processes:
		process.start()
	collected = dict(results.get(timeout=60) for _ in processes)
	for process in processes:
		process.join(timeout=60)
	return collected
