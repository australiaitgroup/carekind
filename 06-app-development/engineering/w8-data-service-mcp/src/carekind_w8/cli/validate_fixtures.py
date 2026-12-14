"""W8 合成数据校验（第 03 步）：只读检查 fixtures/ 的 JSON 结构、ID 引用和关联关系。

这是本步的最小数据约定，不是第 04 步的 domain schema、repository 或 service。
校验只读：不修改、不修复、不新建任何文件。数据合法退出码 0；发现错误退出码 1；目录不存在退出码 2。
"未确认"和"修改后待重新确认"是合法的教学状态，不算错误。
在 W8 目录运行：
	.venv/bin/python -m carekind_w8.cli.validate_fixtures --fixtures fixtures
"""

import argparse
import json
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

W8_DIR: Path = Path(__file__).resolve().parents[3]
DEFAULT_FIXTURES_DIR: Path = W8_DIR / "fixtures"
MANIFEST_FILE: str = "manifest.json"

ROLE_STAFF: str = "staff"
ROLE_FAMILY: str = "family"
# 每种角色必须有、且只有自己的范围字段：员工按班次分配，家属只关联住户
ROLE_SCOPE_FIELD: dict[str, str] = {ROLE_STAFF: "assigned_shift_ids", ROLE_FAMILY: "related_resident_ids"}

# 字段类型（写进错误信息，所以用中文描述）
TEXT, INTEGER, BOOLEAN, TEXT_LIST, OBJECT_LIST, TIMESTAMP = (
	"非空字符串", "整数", "true/false", "字符串列表", "对象列表", "带时区的 ISO 8601 时间",
)

# 检查项，按输出顺序排列
CHECK_SHAPE = "JSON 可读，必要字段和类型正确"
CHECK_UNIQUE = "各实体 ID 唯一"
CHECK_REFERENCES = "引用的机构、员工、住户、班次、任务存在"
CHECK_SCOPE = "任务、班次、住户、员工的机构和分配关系一致"
CHECK_TRANSCRIPT_LINK = "转录与所引用任务的住户、机构一致"
CHECK_VERSIONS = "版本号不重复，current_version 是实际存在的最新版本"
CHECK_CONFIRMATIONS = "确认记录指向真实版本，确认人存在且属于相应机构"
CHECK_MANIFEST = "manifest 的文件清单和记录数量正确"
CHECK_ORDER: tuple[str, ...] = (
	CHECK_SHAPE, CHECK_UNIQUE, CHECK_REFERENCES, CHECK_SCOPE,
	CHECK_TRANSCRIPT_LINK, CHECK_VERSIONS, CHECK_CONFIRMATIONS, CHECK_MANIFEST,
)

STATE_CONFIRMED = "当前版本已确认"
STATE_UNCONFIRMED = "当前版本未确认"
STATE_NEEDS_RECONFIRM = "修改后待重新确认"


@dataclass(frozen=True)
class FileSpec:
	file: str
	id_field: str
	fields: dict[str, str]


FILE_SPECS: tuple[FileSpec, ...] = (
	FileSpec("organisations.json", "organisation_id", {"organisation_id": TEXT, "name": TEXT}),
	FileSpec("principals.json", "principal_id", {
		"principal_id": TEXT, "display_name": TEXT, "role": TEXT, "organisation_id": TEXT,
	}),
	FileSpec("residents.json", "resident_id", {
		"resident_id": TEXT, "organisation_id": TEXT, "display_name": TEXT, "room": TEXT,
		"daily_preferences": TEXT_LIST,
	}),
	FileSpec("shifts.json", "shift_id", {
		"shift_id": TEXT, "organisation_id": TEXT, "name": TEXT,
		"starts_at": TIMESTAMP, "ends_at": TIMESTAMP, "assignments": OBJECT_LIST,
	}),
	FileSpec("tasks.json", "task_id", {
		"task_id": TEXT, "organisation_id": TEXT, "shift_id": TEXT, "resident_id": TEXT,
		"assigned_staff_id": TEXT, "title": TEXT, "details": TEXT,
	}),
	FileSpec("transcripts.json", "transcript_id", {
		"transcript_id": TEXT, "task_id": TEXT, "resident_id": TEXT, "organisation_id": TEXT,
		"current_version": INTEGER, "versions": OBJECT_LIST, "confirmations": OBJECT_LIST,
	}),
)
SPECS_BY_FILE: dict[str, FileSpec] = {spec.file: spec for spec in FILE_SPECS}

NESTED_FIELDS: dict[str, dict[str, str]] = {
	"assignments": {"staff_id": TEXT, "resident_ids": TEXT_LIST},
	"versions": {"version": INTEGER, "text": TEXT, "created_by": TEXT, "created_at": TIMESTAMP, "note": TEXT},
	"confirmations": {"version": INTEGER, "confirmed_by": TEXT, "confirmed_at": TIMESTAMP},
}
MANIFEST_FIELDS: dict[str, str] = {
	"dataset_id": TEXT, "dataset_version": TEXT, "maintainer": TEXT, "synthetic": BOOLEAN,
	"example_now": TIMESTAMP, "files": OBJECT_LIST,
}
MANIFEST_ENTRY_FIELDS: dict[str, str] = {"file": TEXT, "purpose": TEXT, "record_count": INTEGER}

Record = dict[str, Any]


@dataclass(frozen=True)
class Issue:
	check: str
	file: str
	record_id: str
	field: str
	reason: str

	def format(self) -> str:
		return f"{self.file} · {self.record_id} · {self.field}：{self.reason}"


@dataclass
class ValidationReport:
	issues: list[Issue] = field(default_factory=list)
	# 结构检查失败时不做关联检查，避免一处坏数据引出一串连带错误
	relations_checked: bool = False
	record_counts: dict[str, int] = field(default_factory=dict)
	transcript_states: list[tuple[str, str, str]] = field(default_factory=list)
	manifest: Record = field(default_factory=dict)

	@property
	def is_valid(self) -> bool:
		return not self.issues


def parse_timestamp(value: Any) -> datetime | None:
	if not isinstance(value, str):
		return None
	try:
		parsed = datetime.fromisoformat(value)
	except ValueError:
		return None
	return parsed if parsed.tzinfo is not None else None


def matches_type(value: Any, kind: str) -> bool:
	if kind == TEXT:
		return isinstance(value, str) and value.strip() != ""
	if kind == INTEGER:
		# bool 是 int 的子类，true 不能当成版本号 1
		return isinstance(value, int) and not isinstance(value, bool)
	if kind == BOOLEAN:
		return isinstance(value, bool)
	if kind == TEXT_LIST:
		return isinstance(value, list) and all(isinstance(item, str) and item.strip() for item in value)
	if kind == OBJECT_LIST:
		return isinstance(value, list) and all(isinstance(item, dict) for item in value)
	if kind == TIMESTAMP:
		return parse_timestamp(value) is not None
	raise ValueError(f"未知字段类型：{kind}")


def check_fields(record: Record, fields: dict[str, str], file: str, record_id: str, prefix: str = "") -> list[Issue]:
	issues: list[Issue] = []
	for name, kind in fields.items():
		path = f"{prefix}{name}"
		if name not in record:
			issues.append(Issue(CHECK_SHAPE, file, record_id, path, "缺少必要字段"))
		elif not matches_type(record[name], kind):
			issues.append(Issue(CHECK_SHAPE, file, record_id, path, f"类型应为{kind}，实际是 {json.dumps(record[name], ensure_ascii=False)}"))
	return issues


def read_json(path: Path, file: str) -> tuple[Any, list[Issue]]:
	if not path.is_file():
		return None, [Issue(CHECK_SHAPE, file, "—", "—", "文件不存在")]
	try:
		return json.loads(path.read_text(encoding="utf-8")), []
	except json.JSONDecodeError as error:
		return None, [Issue(CHECK_SHAPE, file, "—", "—", f"不是合法 JSON（第 {error.lineno} 行第 {error.colno} 列：{error.msg}）")]
	except UnicodeDecodeError as error:
		return None, [Issue(CHECK_SHAPE, file, "—", "—", f"不是 UTF-8 文本：{error.reason}")]


def label_of(record: Any, id_field: str, index: int) -> str:
	if isinstance(record, dict) and matches_type(record.get(id_field), TEXT):
		return record[id_field]
	return f"第 {index + 1} 条记录"


def check_record_shape(spec: FileSpec, record: Any, index: int) -> list[Issue]:
	record_id = label_of(record, spec.id_field, index)
	if not isinstance(record, dict):
		return [Issue(CHECK_SHAPE, spec.file, record_id, "—", "每条记录必须是 JSON 对象")]
	issues = check_fields(record, spec.fields, spec.file, record_id)
	for list_field, nested in NESTED_FIELDS.items():
		if list_field in spec.fields and matches_type(record.get(list_field), OBJECT_LIST):
			for position, item in enumerate(record[list_field]):
				issues += check_fields(item, nested, spec.file, record_id, f"{list_field}[{position}].")
	if spec.file == "principals.json" and "role" in record:
		issues += check_role_fields(record, record_id)
	return issues


def check_role_fields(principal: Record, record_id: str) -> list[Issue]:
	role = principal["role"]
	if role not in ROLE_SCOPE_FIELD:
		return [Issue(CHECK_SHAPE, "principals.json", record_id, "role", f"角色只能是 {' / '.join(ROLE_SCOPE_FIELD)}，实际是 {role!r}")]
	issues = check_fields(principal, {ROLE_SCOPE_FIELD[role]: TEXT_LIST}, "principals.json", record_id)
	for other_role, other_field in ROLE_SCOPE_FIELD.items():
		if other_role != role and other_field in principal:
			issues.append(Issue(CHECK_SHAPE, "principals.json", record_id, other_field, f"{role} 角色不应有 {other_field}（这是 {other_role} 的范围字段）"))
	return issues


def load_fixtures(fixtures_dir: Path, report: ValidationReport) -> tuple[dict[str, list[Record]], Record]:
	"""读取全部文件并检查结构；问题写进 report，返回原样数据供关联检查使用。"""
	records: dict[str, list[Record]] = {}
	for spec in FILE_SPECS:
		data, issues = read_json(fixtures_dir / spec.file, spec.file)
		report.issues += issues
		if data is None:
			continue
		if not isinstance(data, list):
			report.issues.append(Issue(CHECK_SHAPE, spec.file, "—", "—", "顶层必须是 JSON 数组"))
			continue
		for index, record in enumerate(data):
			report.issues += check_record_shape(spec, record, index)
		records[spec.file] = data
		report.record_counts[spec.file] = len(data)

	manifest, issues = read_json(fixtures_dir / MANIFEST_FILE, MANIFEST_FILE)
	report.issues += issues
	if manifest is None:
		return records, {}
	if not isinstance(manifest, dict):
		report.issues.append(Issue(CHECK_SHAPE, MANIFEST_FILE, "—", "—", "顶层必须是 JSON 对象"))
		return records, {}
	report.issues += check_fields(manifest, MANIFEST_FIELDS, MANIFEST_FILE, "manifest")
	if matches_type(manifest.get("files"), OBJECT_LIST):
		for position, entry in enumerate(manifest["files"]):
			report.issues += check_fields(entry, MANIFEST_ENTRY_FIELDS, MANIFEST_FILE, "manifest", f"files[{position}].")
	return records, manifest


class FixtureIndex:
	"""结构检查通过后的数据：按 ID 建索引，供关联检查查找（重复 ID 只保留第一条，另行报错）。"""

	def __init__(self, records: dict[str, list[Record]], manifest: Record) -> None:
		self.records = records
		self.manifest = manifest
		self.example_now: datetime = parse_timestamp(manifest["example_now"])  # type: ignore[assignment]
		self.by_id: dict[str, dict[str, Record]] = {}
		for spec in FILE_SPECS:
			index: dict[str, Record] = {}
			for record in records[spec.file]:
				index.setdefault(record[spec.id_field], record)
			self.by_id[spec.file] = index

	def items(self, file: str) -> Iterator[tuple[str, Record]]:
		id_field = SPECS_BY_FILE[file].id_field
		for record in self.records[file]:
			yield record[id_field], record

	def staff(self) -> Iterator[tuple[str, Record]]:
		return ((pid, p) for pid, p in self.items("principals.json") if p["role"] == ROLE_STAFF)


class RelationChecker:
	"""关联检查。引用不存在时只报一次"不存在"，并跳过依赖该引用的一致性检查。"""

	def __init__(self, index: FixtureIndex) -> None:
		self.index = index
		self.issues: list[Issue] = []

	def report(self, check: str, file: str, record_id: str, field_path: str, reason: str) -> None:
		self.issues.append(Issue(check, file, record_id, field_path, reason))

	def lookup(self, file: str, record_id: str, field_path: str, target_file: str, target_id: str, noun: str) -> Record | None:
		target = self.index.by_id[target_file].get(target_id)
		if target is None:
			self.report(CHECK_REFERENCES, file, record_id, field_path, f"引用的{noun} {target_id} 不存在（{target_file} 中没有）")
		return target

	def same_org(self, file: str, record_id: str, field_path: str, target: Record, target_id: str, noun: str, org_id: str) -> None:
		if target["organisation_id"] != org_id:
			self.report(CHECK_SCOPE, file, record_id, field_path, f"{noun} {target_id} 属于 {target['organisation_id']}，与本记录的机构 {org_id} 不一致")

	def staff_member(self, file: str, record_id: str, field_path: str, staff_id: str, org_id: str, check: str = CHECK_SCOPE) -> Record | None:
		"""引用的操作人必须存在、是 staff，并且属于给定机构。"""
		person = self.lookup(file, record_id, field_path, "principals.json", staff_id, "员工")
		if person is None:
			return None
		if person["role"] != ROLE_STAFF:
			self.report(check, file, record_id, field_path, f"{staff_id} 的角色是 {person['role']}，这里只能是 staff")
		elif person["organisation_id"] != org_id:
			self.report(check, file, record_id, field_path, f"员工 {staff_id} 属于 {person['organisation_id']}，与本记录的机构 {org_id} 不一致")
		return person

	def run(self) -> list[Issue]:
		steps: tuple[Callable[[], None], ...] = (
			self.check_unique_ids, self.check_organisation_refs, self.check_principal_scopes,
			self.check_shifts, self.check_shift_scope_matches_principals, self.check_tasks,
			self.check_transcripts, self.check_manifest,
		)
		for step in steps:
			step()
		return self.issues

	def check_unique_ids(self) -> None:
		for spec in FILE_SPECS:
			seen: set[str] = set()
			for record_id, _ in self.index.items(spec.file):
				if record_id in seen:
					self.report(CHECK_UNIQUE, spec.file, record_id, spec.id_field, "ID 重复")
				seen.add(record_id)

	def check_organisation_refs(self) -> None:
		for spec in FILE_SPECS[1:]:
			for record_id, record in self.index.items(spec.file):
				self.lookup(spec.file, record_id, "organisation_id", "organisations.json", record["organisation_id"], "机构")

	def check_principal_scopes(self) -> None:
		for principal_id, principal in self.index.items("principals.json"):
			org_id = principal["organisation_id"]
			if principal["role"] == ROLE_STAFF:
				for shift_id in principal["assigned_shift_ids"]:
					shift = self.lookup("principals.json", principal_id, "assigned_shift_ids", "shifts.json", shift_id, "班次")
					if shift is not None:
						self.same_org("principals.json", principal_id, "assigned_shift_ids", shift, shift_id, "班次", org_id)
			else:
				for resident_id in principal["related_resident_ids"]:
					resident = self.lookup("principals.json", principal_id, "related_resident_ids", "residents.json", resident_id, "住户")
					if resident is not None:
						self.same_org("principals.json", principal_id, "related_resident_ids", resident, resident_id, "住户", org_id)

	def check_shifts(self) -> None:
		for shift_id, shift in self.index.items("shifts.json"):
			org_id = shift["organisation_id"]
			if parse_timestamp(shift["starts_at"]) >= parse_timestamp(shift["ends_at"]):  # type: ignore[operator]
				self.report(CHECK_SCOPE, "shifts.json", shift_id, "ends_at", "结束时间必须晚于开始时间")
			assigned_staff: set[str] = set()
			for position, assignment in enumerate(shift["assignments"]):
				path = f"assignments[{position}]"
				staff_id = assignment["staff_id"]
				if staff_id in assigned_staff:
					self.report(CHECK_SCOPE, "shifts.json", shift_id, f"{path}.staff_id", f"员工 {staff_id} 在同一班次出现了两次")
				assigned_staff.add(staff_id)
				self.staff_member("shifts.json", shift_id, f"{path}.staff_id", staff_id, org_id)
				for resident_id in assignment["resident_ids"]:
					resident = self.lookup("shifts.json", shift_id, f"{path}.resident_ids", "residents.json", resident_id, "住户")
					if resident is not None:
						self.same_org("shifts.json", shift_id, f"{path}.resident_ids", resident, resident_id, "住户", org_id)

	def check_shift_scope_matches_principals(self) -> None:
		# 分配范围在 principals.json 和 shifts.json 各写一次，两边必须一致，否则后续权限会依据不同的事实
		on_roster: dict[str, set[str]] = {}
		for shift_id, shift in self.index.items("shifts.json"):
			for assignment in shift["assignments"]:
				on_roster.setdefault(assignment["staff_id"], set()).add(shift_id)
		for staff_id, staff in self.index.staff():
			declared = set(staff["assigned_shift_ids"])
			roster = on_roster.get(staff_id, set())
			for shift_id in sorted(declared - roster):
				if shift_id in self.index.by_id["shifts.json"]:
					self.report(CHECK_SCOPE, "principals.json", staff_id, "assigned_shift_ids", f"写了班次 {shift_id}，但 shifts.json 的这个班次没有给 {staff_id} 分配住户")
			for shift_id in sorted(roster - declared):
				self.report(CHECK_SCOPE, "principals.json", staff_id, "assigned_shift_ids", f"shifts.json 的班次 {shift_id} 给 {staff_id} 分配了住户，但这里没有写这个班次")

	def check_tasks(self) -> None:
		for task_id, task in self.index.items("tasks.json"):
			org_id = task["organisation_id"]
			shift = self.lookup("tasks.json", task_id, "shift_id", "shifts.json", task["shift_id"], "班次")
			resident = self.lookup("tasks.json", task_id, "resident_id", "residents.json", task["resident_id"], "住户")
			staff = self.staff_member("tasks.json", task_id, "assigned_staff_id", task["assigned_staff_id"], org_id)
			if shift is not None:
				self.same_org("tasks.json", task_id, "shift_id", shift, task["shift_id"], "班次", org_id)
			if resident is not None:
				self.same_org("tasks.json", task_id, "resident_id", resident, task["resident_id"], "住户", org_id)
			if shift is not None and resident is not None and staff is not None:
				self.check_task_is_assigned(task_id, task, shift)

	def check_task_is_assigned(self, task_id: str, task: Record, shift: Record) -> None:
		# 同一机构不等于已分配：任务的员工必须在该班次里被分配了这位住户
		staff_id, resident_id = task["assigned_staff_id"], task["resident_id"]
		residents_of_staff = {
			rid for assignment in shift["assignments"] if assignment["staff_id"] == staff_id
			for rid in assignment["resident_ids"]
		}
		if resident_id not in residents_of_staff:
			self.report(CHECK_SCOPE, "tasks.json", task_id, "assigned_staff_id", f"员工 {staff_id} 在班次 {task['shift_id']} 没有被分配住户 {resident_id}（同一机构不等于已分配）")

	def check_transcripts(self) -> None:
		for transcript_id, transcript in self.index.items("transcripts.json"):
			task = self.lookup("transcripts.json", transcript_id, "task_id", "tasks.json", transcript["task_id"], "任务")
			if task is not None:
				for field_name in ("resident_id", "organisation_id"):
					if transcript[field_name] != task[field_name]:
						self.report(CHECK_TRANSCRIPT_LINK, "transcripts.json", transcript_id, field_name, f"转录写的是 {transcript[field_name]}，但任务 {task['task_id']} 的 {field_name} 是 {task[field_name]}")
			created_at = self.check_versions(transcript_id, transcript)
			self.check_confirmations(transcript_id, transcript, created_at)

	def check_versions(self, transcript_id: str, transcript: Record) -> dict[int, datetime]:
		"""返回 版本号 → 创建时间（只含第一次出现的版本），供确认检查使用。"""
		created_at: dict[int, datetime] = {}
		org_id = transcript["organisation_id"]
		if not transcript["versions"]:
			self.report(CHECK_VERSIONS, "transcripts.json", transcript_id, "versions", "至少要有一个版本")
		for position, version in enumerate(transcript["versions"]):
			path = f"versions[{position}]"
			number = version["version"]
			if number < 1:
				self.report(CHECK_VERSIONS, "transcripts.json", transcript_id, f"{path}.version", f"版本号必须从 1 开始的正整数，实际是 {number}")
			if number in created_at:
				self.report(CHECK_VERSIONS, "transcripts.json", transcript_id, f"{path}.version", f"版本号 v{number} 重复")
				continue
			created_at[number] = parse_timestamp(version["created_at"])  # type: ignore[assignment]
			if created_at[number] > self.index.example_now:
				self.report(CHECK_VERSIONS, "transcripts.json", transcript_id, f"{path}.created_at", "创建时间晚于 manifest 的固定示例时间 example_now")
			self.staff_member("transcripts.json", transcript_id, f"{path}.created_by", version["created_by"], org_id, CHECK_VERSIONS)
		current = transcript["current_version"]
		if created_at and current not in created_at:
			self.report(CHECK_VERSIONS, "transcripts.json", transcript_id, "current_version", f"current_version 是 v{current}，但 versions 里没有这个版本")
		elif created_at and current != max(created_at):
			self.report(CHECK_VERSIONS, "transcripts.json", transcript_id, "current_version", f"current_version 是 v{current}，但最新版本是 v{max(created_at)}")
		return created_at

	def check_confirmations(self, transcript_id: str, transcript: Record, created_at: dict[int, datetime]) -> None:
		# 确认只属于一个具体版本：不能指向不存在的版本，也不能早于该版本的创建时间（否则就是把旧确认套到新文字上）
		confirmed_versions: set[int] = set()
		for position, confirmation in enumerate(transcript["confirmations"]):
			path = f"confirmations[{position}]"
			number = confirmation["version"]
			confirmed_at = parse_timestamp(confirmation["confirmed_at"])
			self.staff_member("transcripts.json", transcript_id, f"{path}.confirmed_by", confirmation["confirmed_by"], transcript["organisation_id"], CHECK_CONFIRMATIONS)
			if number in confirmed_versions:
				self.report(CHECK_CONFIRMATIONS, "transcripts.json", transcript_id, f"{path}.version", f"v{number} 已经有一条确认记录，本课每个版本只记一次确认")
			confirmed_versions.add(number)
			if confirmed_at > self.index.example_now:  # type: ignore[operator]
				self.report(CHECK_CONFIRMATIONS, "transcripts.json", transcript_id, f"{path}.confirmed_at", "确认时间晚于 manifest 的固定示例时间 example_now")
			if number not in created_at:
				self.report(CHECK_CONFIRMATIONS, "transcripts.json", transcript_id, f"{path}.version", f"确认指向 v{number}，但 versions 里没有这个版本")
			elif confirmed_at < created_at[number]:  # type: ignore[operator]
				self.report(CHECK_CONFIRMATIONS, "transcripts.json", transcript_id, f"{path}.confirmed_at", f"确认时间早于 v{number} 的创建时间")

	def check_manifest(self) -> None:
		manifest = self.index.manifest
		if manifest["synthetic"] is not True:
			self.report(CHECK_MANIFEST, MANIFEST_FILE, "manifest", "synthetic", "本课只允许合成数据，synthetic 必须是 true")
		listed: dict[str, int] = {}
		for position, entry in enumerate(manifest["files"]):
			name = entry["file"]
			if name in listed:
				self.report(CHECK_MANIFEST, MANIFEST_FILE, "manifest", f"files[{position}].file", f"{name} 重复列出")
				continue
			listed[name] = entry["record_count"]
			if name not in SPECS_BY_FILE:
				self.report(CHECK_MANIFEST, MANIFEST_FILE, "manifest", f"files[{position}].file", f"{name} 不是本步约定的数据文件")
			elif entry["record_count"] != len(self.index.records[name]):
				self.report(CHECK_MANIFEST, MANIFEST_FILE, "manifest", f"files[{position}].record_count", f"{name} 写的是 {entry['record_count']} 条，实际有 {len(self.index.records[name])} 条")
		for spec in FILE_SPECS:
			if spec.file not in listed:
				self.report(CHECK_MANIFEST, MANIFEST_FILE, "manifest", "files", f"没有列出 {spec.file}")


def transcript_state(transcript: Record) -> tuple[str, str]:
	"""三种合法状态之一，以及给人看的说明。只看确认记录是否针对 current_version。"""
	current = transcript["current_version"]
	confirmed = sorted({c["version"] for c in transcript["confirmations"]})
	if current in confirmed:
		return STATE_CONFIRMED, f"v{current} 已确认"
	if confirmed:
		older = "、".join(f"v{number}" for number in confirmed)
		return STATE_NEEDS_RECONFIRM, f"当前 v{current} 未确认；{older} 曾确认，不适用于 v{current}"
	return STATE_UNCONFIRMED, f"v{current} 未确认"


def validate_fixtures_dir(fixtures_dir: Path) -> ValidationReport:
	report = ValidationReport()
	records, manifest = load_fixtures(fixtures_dir, report)
	report.manifest = manifest
	if report.issues:
		return report
	index = FixtureIndex(records, manifest)
	report.issues += RelationChecker(index).run()
	report.relations_checked = True
	if report.is_valid:
		report.transcript_states = [
			(transcript_id, *transcript_state(transcript)) for transcript_id, transcript in index.items("transcripts.json")
		]
	return report


def print_report(report: ValidationReport, shown_dir: str) -> None:
	print(f"W8 合成数据校验（只读，不修改任何文件）· 目录：{shown_dir}")
	manifest = report.manifest
	if manifest:
		print(f"数据集 {manifest.get('dataset_id')} v{manifest.get('dataset_version')} · 维护人 {manifest.get('maintainer')} · synthetic={manifest.get('synthetic')} · 固定示例时间 {manifest.get('example_now')}")
	print("\n文件与记录数")
	for spec in FILE_SPECS:
		count = report.record_counts.get(spec.file)
		print(f"  {spec.file:<20} {'未读取' if count is None else f'{count} 条'}")

	failed_checks = {issue.check for issue in report.issues}
	print("\n检查项")
	for check in CHECK_ORDER:
		if check in failed_checks:
			mark = "❌"
		elif check == CHECK_SHAPE or report.relations_checked:
			mark = "✅"
		else:
			mark = "⏸ 跳过（先修正结构错误）"
		print(f"  {mark} {check}")

	if report.issues:
		print(f"\n错误（{len(report.issues)} 个；格式：文件 · 记录 ID · 字段：原因）")
		for issue in report.issues:
			print(f"  ❌ {issue.format()}")
		print(f"\n结果：失败，{len(report.issues)} 个错误。校验器不会自动修改数据，请手动修正后重新运行。")
		return

	print("\n转录状态（三种都是合法的教学数据）")
	for transcript_id, state, detail in report.transcript_states:
		print(f"  {transcript_id}：{state}（{detail}）")
	print("\n结果：通过，0 个错误。")
	print("这只说明数据结构和关联一致；权限、读取住户和任务、创建 Draft 等业务逻辑尚未实现。")


def main(argv: list[str] | None = None) -> int:
	parser = argparse.ArgumentParser(
		prog="python -m carekind_w8.cli.validate_fixtures",
		description="只读校验 W8 合成数据（fixtures/）的结构和关联。数据合法退出码 0；发现错误退出码 1；目录不存在退出码 2。",
	)
	parser.add_argument("--fixtures", default=None, help="fixtures 目录；相对路径按当前目录解析。不写时用 W8 目录下的 fixtures/")
	args = parser.parse_args(argv)
	fixtures_dir = Path(args.fixtures) if args.fixtures else DEFAULT_FIXTURES_DIR
	shown_dir = args.fixtures or "<W8>/fixtures"
	if not fixtures_dir.is_dir():
		print(f"找不到 fixtures 目录：{shown_dir}（相对路径按当前目录 {Path.cwd().name}/ 解析）", file=sys.stderr)
		return 2
	report = validate_fixtures_dir(fixtures_dir)
	print_report(report, shown_dir)
	return 0 if report.is_valid else 1


if __name__ == "__main__":
	sys.exit(main())
