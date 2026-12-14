"""W8 第 06 步：从第 03 步的 fixtures JSON 读取住户、班次、任务和转录（ResidentRepository、TaskRepository、
TranscriptRepository 的真实实现）。

第 08 步起还实现 PersonnelSource（JsonPersonnelSource）：可信入口从同一份快照里取人员和班次分配，建立身份和范围。

文件什么时候被读取（本课的"固定快照"边界）：
- 构造 JsonFixtureStore 不碰磁盘。第一次查询（或启动代码主动调用 load()）时，一次读入 manifest.json 和五个业务文件，
  全部解析成 records.py 的记录，并记下每个文件的 SHA-256，组成快照编号 snapshot_id；
- 之后整个进程都只用这份快照，不再重新读取。演示期间不要修改 fixtures；改了以后要重新启动进程才会读到新内容；
- 读取失败（文件缺失、JSON 损坏、必要数据无效）抛 DataAccessError，不缓存半份数据，下次查询会重新尝试。
"当前版本"（TranscriptRecord.current_version）指这份快照里的版本。快照不能阻止别人在磁盘上修改文件，
也不能和 SQLite 事务合成一个事务：它只是本课约定的教学边界，不是生产环境的并发控制。

文件位置只来自受控配置：启动代码传入目录（默认是 W8 的 fixtures/），文件名是下面的固定常量；
查询参数只有 ID，不能指定路径。本模块只用标准库、domain 和 ports，不导入 MCP、sqlite3 或 W7。
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from carekind_w8.adapters.json_parsing import (
	FixtureDataInvalid,
	parse_principals,
	parse_residents,
	parse_shift_assignments,
	parse_shifts,
	parse_tasks,
	parse_transcripts,
	require_synthetic_manifest,
)
from carekind_w8.ports.records import (
	AccessScope,
	DataAccessError,
	PersonnelFacts,
	PrincipalRecord,
	ResidentRecord,
	ShiftAssignmentRecord,
	ShiftRecord,
	TaskRecord,
	TranscriptRecord,
)

MANIFEST_FILE: str = "manifest.json"
PRINCIPALS_FILE: str = "principals.json"
RESIDENTS_FILE: str = "residents.json"
SHIFTS_FILE: str = "shifts.json"
TASKS_FILE: str = "tasks.json"
TRANSCRIPTS_FILE: str = "transcripts.json"
# 快照包含的全部文件。第 08 步加入 principals.json：身份、分配范围和业务数据来自同一次读取，
# 所以 snapshot_id 和第 06 步的值不同。organisations.json 不在里面：机构只用 ID 比对，不需要机构名称
SNAPSHOT_FILES: tuple[str, ...] = (MANIFEST_FILE, PRINCIPALS_FILE, RESIDENTS_FILE, SHIFTS_FILE, TASKS_FILE, TRANSCRIPTS_FILE)


def default_fixture_directory() -> Path:
	"""W8 目录下的 fixtures/。从本文件位置推算，不依赖当前目录。"""
	return Path(__file__).resolve().parents[3] / "fixtures"


@dataclass(frozen=True)
class FixtureSnapshot:
	"""一次读取得到的全部记录，以及它对应的文件内容哈希。"""

	directory: Path
	dataset_id: str
	dataset_version: str
	file_sha256: tuple[tuple[str, str], ...]
	residents: dict[str, ResidentRecord]
	shifts: dict[str, ShiftRecord]
	tasks: dict[str, TaskRecord]
	transcripts: dict[str, TranscriptRecord]
	principals: dict[str, PrincipalRecord]
	shift_assignments: tuple[ShiftAssignmentRecord, ...]

	@property
	def snapshot_id(self) -> str:
		combined = "\n".join(f"{name}:{digest}" for name, digest in self.file_sha256)
		return hashlib.sha256(combined.encode("utf-8")).hexdigest()[:16]

	def changed_files(self) -> tuple[str, ...]:
		"""和读取时相比，磁盘上内容变了（或已经不在）的文件。只用于提醒"需要重启"，不会更新快照。"""
		changed: list[str] = []
		for name, digest in self.file_sha256:
			path = self.directory / name
			if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
				changed.append(name)
		return tuple(changed)


def read_json_file(directory: Path, name: str) -> tuple[object, str]:
	"""读取一个固定文件名的 JSON。返回解析结果和原始字节的 SHA-256。错误信息只写文件名和原因类别，不写内容。"""
	path = directory / name
	try:
		raw = path.read_bytes()
	except FileNotFoundError:
		raise DataAccessError("load_fixtures", f"文件缺失：{name}") from None
	except OSError as error:
		raise DataAccessError("load_fixtures", f"文件无法读取：{name}") from error
	try:
		return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()
	except (UnicodeDecodeError, json.JSONDecodeError):
		raise DataAccessError("load_fixtures", f"JSON 格式损坏：{name}") from None


def load_snapshot(directory: Path) -> FixtureSnapshot:
	documents: dict[str, object] = {}
	hashes: list[tuple[str, str]] = []
	for name in SNAPSHOT_FILES:
		documents[name], digest = read_json_file(directory, name)
		hashes.append((name, digest))
	try:
		dataset_id, dataset_version = require_synthetic_manifest(documents[MANIFEST_FILE])
		return FixtureSnapshot(
			directory=directory,
			dataset_id=dataset_id,
			dataset_version=dataset_version,
			file_sha256=tuple(hashes),
			residents=parse_residents(documents[RESIDENTS_FILE]),
			shifts=parse_shifts(documents[SHIFTS_FILE]),
			tasks=parse_tasks(documents[TASKS_FILE]),
			transcripts=parse_transcripts(documents[TRANSCRIPTS_FILE]),
			principals=parse_principals(documents[PRINCIPALS_FILE]),
			shift_assignments=parse_shift_assignments(documents[SHIFTS_FILE]),
		)
	except FixtureDataInvalid as error:
		raise DataAccessError("load_fixtures", f"数据无效：{error}") from None


class JsonFixtureStore:
	"""持有一份固定快照。三个 repository 共用它，所以住户、任务、转录来自同一次读取。"""

	def __init__(self, directory: Path | None = None) -> None:
		self._directory: Path = (directory or default_fixture_directory()).resolve()
		self._snapshot: FixtureSnapshot | None = None

	@property
	def directory(self) -> Path:
		return self._directory

	def load(self) -> FixtureSnapshot:
		"""第一次调用时读取并固定快照；之后直接返回同一份，不重新读取磁盘。"""
		if self._snapshot is None:
			self._snapshot = load_snapshot(self._directory)
		return self._snapshot


class JsonPersonnelSource:
	"""PersonnelSource 的 JSON 实现：人员、班次分配、班次、住户都取自同一份固定快照。"""

	def __init__(self, store: JsonFixtureStore) -> None:
		self._store: JsonFixtureStore = store

	def load_personnel(self) -> PersonnelFacts:
		snapshot = self._store.load()
		return PersonnelFacts(snapshot.snapshot_id, snapshot.principals, snapshot.shifts, snapshot.residents,
			snapshot.shift_assignments)


class JsonResidentRepository:
	def __init__(self, store: JsonFixtureStore) -> None:
		self._store: JsonFixtureStore = store

	def get_resident(self, resident_id: str, scope: AccessScope) -> ResidentRecord | None:
		resident = self._store.load().residents.get(resident_id)
		if resident is None or not scope.includes_resident(resident):
			return None
		return resident


class JsonTaskRepository:
	def __init__(self, store: JsonFixtureStore) -> None:
		self._store: JsonFixtureStore = store

	def get_shift(self, shift_id: str, scope: AccessScope) -> ShiftRecord | None:
		shift = self._store.load().shifts.get(shift_id)
		if shift is None or not scope.includes_shift(shift):
			return None
		return shift

	def list_tasks_for_shift(self, shift_id: str, scope: AccessScope) -> tuple[TaskRecord, ...]:
		tasks = self._store.load().tasks.values()
		visible = [task for task in tasks if task.shift_id == shift_id and scope.includes_task(task)]
		return tuple(sorted(visible, key=lambda task: task.task_id))

	def get_task(self, task_id: str, scope: AccessScope) -> TaskRecord | None:
		task = self._store.load().tasks.get(task_id)
		if task is None or not scope.includes_task(task):
			return None
		return task


class JsonTranscriptRepository:
	"""转录本身没有分配信息：要靠它所属的任务判断是否在范围内（与内存 fake 的规则相同）。"""

	def __init__(self, store: JsonFixtureStore) -> None:
		self._store: JsonFixtureStore = store

	def get_transcript(self, transcript_id: str, scope: AccessScope) -> TranscriptRecord | None:
		snapshot = self._store.load()
		transcript = snapshot.transcripts.get(transcript_id)
		if transcript is None or transcript.organisation_id != scope.organisation_id:
			return None
		task = snapshot.tasks.get(transcript.task_id)
		if task is None or task.resident_id != transcript.resident_id or not scope.includes_task(task):
			return None
		return transcript
