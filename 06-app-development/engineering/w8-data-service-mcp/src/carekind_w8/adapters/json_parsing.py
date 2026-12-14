"""W8 第 06 步：把 fixtures 里解析出的 JSON 数据（dict / list）逐字段检查，转换成 records.py 的记录。

这里是系统边界（读入外部文件），所以检查要严：缺字段、类型不对、时间没有时区、ID 重复、版本引用不存在，
都抛 FixtureDataInvalid，由 json_fixtures.py 转成 DataAccessError，不能当作"查无记录"。
shifts.json 的 assignments 不进入 ShiftRecord：第 08 步把它单独解析成 ShiftAssignmentRecord，
连同 principals.json 一起交给可信入口建立身份（carekind_w8.access.identity），再经 AccessScope 传给 repository。
错误说明只写文件、记录 ID 和字段名，不写字段内容（转录正文、住户资料不能进错误信息）。
"""

from collections.abc import Callable
from datetime import datetime

from carekind_w8.ports.records import (
	PrincipalRecord,
	ResidentRecord,
	ShiftAssignmentRecord,
	ShiftRecord,
	TaskRecord,
	TranscriptConfirmation,
	TranscriptRecord,
	TranscriptVersion,
)


class FixtureDataInvalid(Exception):
	"""fixtures 的内容不符合读取约定。"""


class Fields:
	"""从一条 JSON 对象里按类型取字段；失败时说明是哪个文件、哪条记录、哪个字段。"""

	def __init__(self, item: object, where: str) -> None:
		if not isinstance(item, dict):
			raise FixtureDataInvalid(f"{where}：应是 JSON 对象")
		self._item: dict[str, object] = item
		self._where: str = where

	def fail(self, name: str, reason: str) -> FixtureDataInvalid:
		return FixtureDataInvalid(f"{self._where} · {name}：{reason}")

	def text(self, name: str) -> str:
		value = self._item.get(name)
		if not isinstance(value, str) or not value.strip():
			raise self.fail(name, "缺少或不是非空字符串")
		return value

	def integer(self, name: str) -> int:
		value = self._item.get(name)
		# bool 是 int 的子类，要单独排除
		if not isinstance(value, int) or isinstance(value, bool) or value < 1:
			raise self.fail(name, "缺少或不是 >= 1 的整数")
		return value

	def flag(self, name: str) -> bool:
		value = self._item.get(name)
		if not isinstance(value, bool):
			raise self.fail(name, "缺少或不是 true/false")
		return value

	def texts(self, name: str) -> tuple[str, ...]:
		value = self._item.get(name)
		if not isinstance(value, list) or not all(isinstance(entry, str) and entry.strip() for entry in value):
			raise self.fail(name, "缺少或不是字符串列表")
		return tuple(value)

	def absent(self, name: str, reason: str) -> None:
		if name in self._item:
			raise self.fail(name, reason)

	def moment(self, name: str) -> datetime:
		value = self._item.get(name)
		try:
			parsed = datetime.fromisoformat(value) if isinstance(value, str) else None
		except ValueError:
			parsed = None
		if parsed is None or parsed.tzinfo is None:
			raise self.fail(name, "缺少或不是带时区的 ISO 8601 时间")
		return parsed

	def objects(self, name: str) -> list[object]:
		value = self._item.get(name)
		if not isinstance(value, list):
			raise self.fail(name, "缺少或不是列表")
		return value


def index_records[Record](document: object, file_name: str, id_field: str, build: Callable[[Fields], Record]) -> dict[str, Record]:
	"""顶层必须是列表；每条用 build 转换；ID 不能重复。"""
	if not isinstance(document, list):
		raise FixtureDataInvalid(f"{file_name}：顶层应是列表")
	indexed: dict[str, Record] = {}
	for position, item in enumerate(document):
		record_id = item.get(id_field) if isinstance(item, dict) else None
		where = f"{file_name} · {record_id if isinstance(record_id, str) else f'第 {position + 1} 条'}"
		record = build(Fields(item, where))
		key = getattr(record, id_field)
		if key in indexed:
			raise FixtureDataInvalid(f"{where} · {id_field}：ID 重复")
		indexed[key] = record
	return indexed


def require_synthetic_manifest(document: object) -> tuple[str, str]:
	"""只读取声明为合成数据的数据集。返回 (dataset_id, dataset_version)。"""
	fields = Fields(document, "manifest.json")
	if fields.flag("synthetic") is not True:
		raise fields.fail("synthetic", "必须是 true：W8 只读取合成教学数据")
	return fields.text("dataset_id"), fields.text("dataset_version")


def parse_residents(document: object) -> dict[str, ResidentRecord]:
	return index_records(document, "residents.json", "resident_id", lambda item: ResidentRecord(
		item.text("resident_id"), item.text("organisation_id"), item.text("display_name"), item.text("room"),
		item.texts("daily_preferences"),
	))


def parse_shifts(document: object) -> dict[str, ShiftRecord]:
	return index_records(document, "shifts.json", "shift_id", lambda item: ShiftRecord(
		item.text("shift_id"), item.text("organisation_id"), item.text("name"), item.moment("starts_at"), item.moment("ends_at"),
	))


# 每种角色只有自己的范围字段（与第 03 步 validate_fixtures 的约定相同）
SCOPE_FIELD_BY_ROLE: dict[str, str] = {"staff": "assigned_shift_ids", "family": "related_resident_ids"}


def parse_principal(item: Fields) -> PrincipalRecord:
	role = item.text("role")
	if role not in SCOPE_FIELD_BY_ROLE:
		raise item.fail("role", f"只能是 {' / '.join(SCOPE_FIELD_BY_ROLE)}")
	for other_role, other_field in SCOPE_FIELD_BY_ROLE.items():
		if other_role != role:
			item.absent(other_field, f"{role} 不应有这个字段（这是 {other_role} 的范围字段）")
	own = item.texts(SCOPE_FIELD_BY_ROLE[role])
	return PrincipalRecord(
		item.text("principal_id"), item.text("display_name"), role, item.text("organisation_id"),
		own if role == "staff" else (), own if role == "family" else (),
	)


def parse_principals(document: object) -> dict[str, PrincipalRecord]:
	return index_records(document, "principals.json", "principal_id", parse_principal)


def parse_shift_assignments(document: object) -> tuple[ShiftAssignmentRecord, ...]:
	"""shifts.json 每个班次的 assignments。同一班次里同一员工只能出现一次。先由 parse_shifts 检查过顶层结构。"""
	assignments: list[ShiftAssignmentRecord] = []
	for raw_shift in document if isinstance(document, list) else ():
		shift = Fields(raw_shift, "shifts.json")
		shift_id = shift.text("shift_id")
		seen: set[str] = set()
		for raw in shift.objects("assignments"):
			entry = Fields(raw, f"shifts.json · {shift_id} · assignments")
			staff_id = entry.text("staff_id")
			if staff_id in seen:
				raise entry.fail("staff_id", f"{staff_id} 在这个班次里重复出现")
			seen.add(staff_id)
			assignments.append(ShiftAssignmentRecord(shift_id, staff_id, entry.texts("resident_ids")))
	return tuple(assignments)


def parse_tasks(document: object) -> dict[str, TaskRecord]:
	return index_records(document, "tasks.json", "task_id", lambda item: TaskRecord(
		item.text("task_id"), item.text("organisation_id"), item.text("shift_id"), item.text("resident_id"),
		item.text("assigned_staff_id"), item.text("title"), item.text("details"),
	))


def parse_transcript(item: Fields) -> TranscriptRecord:
	versions = tuple(
		TranscriptVersion(entry.integer("version"), entry.text("text"), entry.text("created_by"), entry.moment("created_at"),
			entry.text("note"))
		for entry in (Fields(raw, f"{item.text('transcript_id')} · versions") for raw in item.objects("versions"))
	)
	confirmations = tuple(
		TranscriptConfirmation(entry.integer("version"), entry.text("confirmed_by"), entry.moment("confirmed_at"))
		for entry in (Fields(raw, f"{item.text('transcript_id')} · confirmations") for raw in item.objects("confirmations"))
	)
	if len({version.version for version in versions}) != len(versions):
		raise item.fail("versions", "版本号重复")
	try:
		return TranscriptRecord(
			item.text("transcript_id"), item.text("organisation_id"), item.text("task_id"), item.text("resident_id"),
			item.integer("current_version"), versions, confirmations,
		)
	except ValueError:
		# TranscriptRecord 自己检查：current_version 和确认记录都要指向已有的版本
		raise item.fail("current_version / confirmations", "指向了不存在的版本") from None


def parse_transcripts(document: object) -> dict[str, TranscriptRecord]:
	return index_records(document, "transcripts.json", "transcript_id", parse_transcript)
