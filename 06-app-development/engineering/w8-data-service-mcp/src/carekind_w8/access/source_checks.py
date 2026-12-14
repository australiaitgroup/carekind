"""W8 第 08 步：创建 Draft 前对来源的纯检查（住户、任务、转录）。不读文件、不写数据库、不生成 Draft 正文。

沿用第 04 步 docs/contracts.md "检查顺序"的第 4–6 步（第 1–3 步：输入校验、角色、幂等，由后续 service 先做）：
4. 三个来源都必须可见，否则 RESOURCE_UNAVAILABLE；都可见但互相对不上（机构、住户、任务）→ INVALID_ARGUMENT；
5. expected_transcript_version ≠ 当前版本 → VERSION_CONFLICT（调用者看得到这份转录，才告诉它当前版本号）；
6. 当前版本没有针对它的确认记录 → CONFIRMATION_REQUIRED。v1 的确认不能当成 v2 已确认。
先判断可见性，再看关联、版本和确认：否则无权查看的人能从错误代码推断别人转录的状态。
"当前版本"是调用方传入的这份快照里的版本：快照不能阻止别人在磁盘上修改转录，这里没有解决生产环境的实时并发问题。
"""

from carekind_w8.access.permissions import require_visible
from carekind_w8.domain.errors import ContractError, ErrorCode, invalid_argument
from carekind_w8.domain.models import CreateProgressNoteDraftInput, TranscriptSourceRef
from carekind_w8.ports.records import ResidentRecord, TaskRecord, TranscriptRecord

# 与第 03 步 validate_fixtures 的三种状态写法相同
STATE_CONFIRMED: str = "当前版本已确认"
STATE_UNCONFIRMED: str = "当前版本未确认"
STATE_NEEDS_RECONFIRM: str = "修改后待重新确认"


def confirmation_state(transcript: TranscriptRecord) -> str:
	"""只看有没有针对 current_version 的确认记录；旧版本的确认只说明"曾确认"，不适用于当前版本。"""
	confirmed_versions = {confirmation.version for confirmation in transcript.confirmations}
	if transcript.current_version in confirmed_versions:
		return STATE_CONFIRMED
	return STATE_NEEDS_RECONFIRM if confirmed_versions else STATE_UNCONFIRMED


def check_sources_match(resident: ResidentRecord, task: TaskRecord, transcript: TranscriptRecord) -> None:
	"""三个来源都已可见时，检查它们互相对应。说明只写字段名和固定原因，不回显 ID 以外的内容。"""
	organisations = {resident.organisation_id, task.organisation_id, transcript.organisation_id}
	if len(organisations) != 1:
		raise invalid_argument("resident_id", "住户、任务和转录不属于同一个机构")
	if task.resident_id != resident.resident_id:
		raise invalid_argument("task_id", "这个任务不属于请求里的住户")
	if transcript.task_id != task.task_id:
		raise invalid_argument("transcript_id", "这份转录不属于请求里的任务")
	if transcript.resident_id != resident.resident_id:
		raise invalid_argument("transcript_id", "这份转录不属于请求里的住户")


def check_expected_version(transcript: TranscriptRecord, expected_version: int) -> None:
	if expected_version != transcript.current_version:
		raise ContractError(ErrorCode.VERSION_CONFLICT, field="expected_transcript_version",
			public_details={"current_transcript_version": transcript.current_version},
			internal_detail=f"{transcript.transcript_id} 预期 v{expected_version}，当前 v{transcript.current_version}")


def check_current_version_confirmed(transcript: TranscriptRecord) -> None:
	state = confirmation_state(transcript)
	if state != STATE_CONFIRMED:
		raise ContractError(ErrorCode.CONFIRMATION_REQUIRED, field="transcript_id",
			internal_detail=f"{transcript.transcript_id} v{transcript.current_version}：{state}")


def check_draft_sources(request: CreateProgressNoteDraftInput, resident: ResidentRecord | None, task: TaskRecord | None,
		transcript: TranscriptRecord | None) -> TranscriptSourceRef:
	"""传入的是 repository 按 AccessScope 取回的记录（None = 不存在或不可见）。全部通过才返回 Draft 要依据的来源。"""
	visible_resident = require_visible(resident, "resident_id")
	visible_task = require_visible(task, "task_id")
	visible_transcript = require_visible(transcript, "transcript_id")
	requested = (request.resident_id, request.task_id, request.transcript_id)
	if requested != (visible_resident.resident_id, visible_task.task_id, visible_transcript.transcript_id):
		raise ValueError("传入的记录不是按请求里的 ID 取回的")
	check_sources_match(visible_resident, visible_task, visible_transcript)
	check_expected_version(visible_transcript, request.expected_transcript_version)
	check_current_version_confirmed(visible_transcript)
	return TranscriptSourceRef(visible_transcript.transcript_id, visible_transcript.current_version,
		visible_task.task_id, visible_resident.resident_id)
