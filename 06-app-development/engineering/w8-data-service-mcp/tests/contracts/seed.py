"""第 05 步契约测试的种子数据：从第 03 步 fixtures 手工抄写成记录对象。

fake 不读 fixtures 文件，所以这里手工构造；test_seed_matches_fixtures.py 会和 JSON 逐字段核对，防止两边不一致。
AccessScope 代表"service 已经算好的范围"（计算规则在第 08 步），这里直接按 principals.json + shifts.json 的分配写出。
政策片段取自 W7 已保存的运行记录 runs/retrieval-demo-001（2026-12-07，role=family）；本步没有重新检索。
"""

from datetime import date, datetime, timedelta, timezone

from carekind_w8.domain.models import (
	PolicyHit,
	PolicyIndexRef,
	ShiftAssignmentScope,
)
from carekind_w8.domain.models import PolicySourceRef as Src
from carekind_w8.ports.records import (
	AccessScope,
	ResidentRecord,
	ShiftRecord,
	TaskRecord,
	TranscriptConfirmation,
	TranscriptRecord,
	TranscriptVersion,
)

AEDT = timezone(timedelta(hours=11))


def at(hour: int, minute: int = 0) -> datetime:
	return datetime(2026, 12, 11, hour, minute, tzinfo=AEDT)


# fixtures/manifest.json 的 example_now
EXAMPLE_NOW: datetime = at(16)

RESIDENTS: tuple[ResidentRecord, ...] = (
	ResidentRecord("RES-A01", "ORG-A", "示例住户 A01", "A-101", ("早餐喜欢配一杯温水", "上午喜欢去活动室听音乐")),
	ResidentRecord("RES-A02", "ORG-A", "示例住户 A02", "A-102", ("天气好时喜欢去花园走走",)),
	ResidentRecord("RES-A03", "ORG-A", "示例住户 A03", "A-103", ("喜欢自己挑选当天的衣服",)),
	ResidentRecord("RES-B01", "ORG-B", "示例住户 B01", "B-201", ("喜欢参加上午的合唱活动",)),
)

SHIFTS: tuple[ShiftRecord, ...] = (
	ShiftRecord("SHIFT-A-AM", "ORG-A", "示例机构 A 早班", at(7), at(15)),
	ShiftRecord("SHIFT-B-AM", "ORG-B", "示例机构 B 早班", at(7), at(15)),
)

TASKS: tuple[TaskRecord, ...] = (
	TaskRecord("TASK-A01", "ORG-A", "SHIFT-A-AM", "RES-A01", "STAFF-A1", "协助早餐", "早餐时在旁协助，按住户习惯准备一杯温水。"),
	TaskRecord("TASK-A02", "ORG-A", "SHIFT-A-AM", "RES-A02", "STAFF-A1", "陪同花园散步", "上午天气合适时陪同住户在花园散步。"),
	TaskRecord("TASK-A03", "ORG-A", "SHIFT-A-AM", "RES-A03", "STAFF-A2", "协助挑选当天衣物", "早上协助住户按自己的意愿挑选衣物。"),
	TaskRecord("TASK-B01", "ORG-B", "SHIFT-B-AM", "RES-B01", "STAFF-B1", "陪同参加合唱活动", "上午陪同住户到活动室参加合唱。"),
)

TRANSCRIPTS: tuple[TranscriptRecord, ...] = (
	TranscriptRecord(
		"TR-A01", "ORG-A", "TASK-A01", "RES-A01", 1,
		(TranscriptVersion(1, "示例住户 A01 早餐吃了吐司，喝了一杯温水，说九点半想去活动室听音乐。", "STAFF-A1", at(8, 40), "首次转录"),),
		(TranscriptConfirmation(1, "STAFF-A1", at(8, 45)),),
	),
	TranscriptRecord(
		"TR-A02", "ORG-A", "TASK-A02", "RES-A02", 1,
		(TranscriptVersion(1, "陪示例住户 A02 在花园散步约十分钟，路上聊了天气，回来后在客厅休息。", "STAFF-A1", at(10, 20), "首次转录"),),
		(),
	),
	TranscriptRecord(
		"TR-A03", "ORG-A", "TASK-A03", "RES-A03", 2,
		(
			TranscriptVersion(1, "协助示例住户 A03 挑选了蓝色外套。", "STAFF-A2", at(9, 30), "首次转录"),
			TranscriptVersion(2, "协助示例住户 A03 挑选了蓝色外套和灰色围巾。", "STAFF-A2", at(11, 5), "编辑：补充了围巾"),
		),
		(TranscriptConfirmation(1, "STAFF-A2", at(9, 35)),),
	),
)

SCOPE_STAFF_A1: AccessScope = AccessScope(
	"ORG-A", "STAFF-A1", (ShiftAssignmentScope("SHIFT-A-AM", ("RES-A01", "RES-A02")),),
)
SCOPE_STAFF_A2: AccessScope = AccessScope("ORG-A", "STAFF-A2", (ShiftAssignmentScope("SHIFT-A-AM", ("RES-A03",)),))
SCOPE_STAFF_B1: AccessScope = AccessScope("ORG-B", "STAFF-B1", (ShiftAssignmentScope("SHIFT-B-AM", ("RES-B01",)),))
STAFF_SCOPES: dict[str, AccessScope] = {"STAFF-A1": SCOPE_STAFF_A1, "STAFF-A2": SCOPE_STAFF_A2, "STAFF-B1": SCOPE_STAFF_B1}

# ---- 政策：W7 已保存的运行记录里 family 的 3 个片段 ----

POLICY_QUESTION: str = "家属探访需要提前多久预约？"
POLICY_AS_OF: date = date(2026, 12, 7)
POLICY_INDEX: PolicyIndexRef = PolicyIndexRef(
	index_path="artifacts/index.v2",
	manifest_sha256="721fbf60399920e6f87b2bf6484d5f893d252098ac1597af140e703ecda6a090",
	model_id="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
	model_revision="e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
)
FAMILY_VISITING_HITS: tuple[PolicyHit, ...] = (
	PolicyHit(
		1, 0.6951, "已预约的家属抵达后，可向前台报出预约姓名，供前台核对已有预约。",
		Src("visiting", "2.0", "sec-03", "到场登记", "visiting@2.0:sec-03:001", "corpus/visiting-current.md", 186, 217),
		None, False,
	),
	PolicyHit(
		2, 0.6896, "家属探访必须至少提前24小时向前台登记预约。本版本取代 1.0 版。本文件为虚构教学资料，不适用于任何真实机构。",
		Src("visiting", "2.0", "sec-02", "预约要求", "visiting@2.0:sec-02:000", "corpus/visiting-current.md", 119, 175),
		None, False,
	),
	PolicyHit(
		3, 0.3844, "需要更改或取消已有预约时，可联系前台处理。",
		Src("visiting", "2.0", "sec-04", "变更预约", "visiting@2.0:sec-04:002", "corpus/visiting-current.md", 228, 249),
		None, False,
	),
)
# 只为 family 准备。W7 原记录里这 3 个片段的 allowed_roles 含 family 和 staff；这里故意不给 staff 准备，
# 只用来检查 fake 按传入的 policy_role 取数，不代表真实检索里 staff 查不到
PREPARED_POLICY_HITS: dict[tuple[str, str], tuple[PolicyHit, ...]] = {("family", POLICY_QUESTION): FAMILY_VISITING_HITS}
