"""第 10 步：用固定模板生成 Draft 正文。不调用模型，同样的来源永远得到同样的正文。

正文只有两部分：
1. 来源信息：住户、任务、转录的编号，转录版本和这一版的确认记录，以及转录原文的 SHA-256（UTF-8）；
2. 已确认的转录原文，逐字照录。
不加诊断、推断、建议或原文没有记载的事实；不写任务标题或住户资料，避免把"任务"写成"已经执行的护理动作"。
原文和版本号都取自同一份已通过 check_draft_sources 的 TranscriptRecord，不另外再读。

SHA-256 只用来核对"草稿照录的是哪一段原文"：拿转录的当前版本原文重新计算，结果相同就说明原文没被改写。
它和 request_fingerprint 不是一回事：指纹判断"是不是同一个创建请求"，只看请求里的四个 ID 和版本号。
"""

import hashlib

from carekind_w8.domain.models import TranscriptSourceRef
from carekind_w8.ports.records import TranscriptConfirmation, TranscriptRecord, TranscriptVersion

BODY_HEADER: str = "【待人工审核的 Progress Note 草稿 · 不是正式护理记录】"
BODY_NOTICE: str = "本草稿由固定模板生成，没有调用模型；只照录下方已确认的转录原文，没有加入诊断、推断或建议。"
SOURCE_HEADING: str = "来源信息"
TEXT_HEADING: str = "已确认的转录原文（逐字照录，未改写）"
HASH_LABEL: str = "转录原文 SHA-256（UTF-8）"


def transcript_text_sha256(text: str) -> str:
	return hashlib.sha256(text.encode("utf-8")).hexdigest()


def current_version_of(transcript: TranscriptRecord) -> TranscriptVersion:
	return next(item for item in transcript.versions if item.version == transcript.current_version)


def current_confirmation_of(transcript: TranscriptRecord) -> TranscriptConfirmation:
	"""调用前 check_draft_sources 已确认当前版本有确认记录；找不到说明调用顺序错了，直接报错。"""
	return next(item for item in transcript.confirmations if item.version == transcript.current_version)


def render_draft_body(transcript: TranscriptRecord, source: TranscriptSourceRef) -> str:
	"""source 是 check_draft_sources 对这份 transcript 返回的结果；两者版本必须一致。"""
	if (source.transcript_id, source.transcript_version) != (transcript.transcript_id, transcript.current_version):
		raise ValueError("正文和来源必须来自同一份通过检查的转录记录")
	version = current_version_of(transcript)
	confirmation = current_confirmation_of(transcript)
	return "\n".join((
		BODY_HEADER,
		BODY_NOTICE,
		"",
		f"{SOURCE_HEADING}：",
		f"- 住户：{source.resident_id}",
		f"- 任务：{source.task_id}",
		f"- 转录：{source.transcript_id} 第 {source.transcript_version} 版（当前版本）",
		f"- 这一版的确认：{confirmation.confirmed_by}，{confirmation.confirmed_at.isoformat()}",
		f"- {HASH_LABEL}：{transcript_text_sha256(version.text)}",
		"",
		f"{TEXT_HEADING}：",
		version.text,
	))
