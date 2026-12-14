"""W8 第 06 步：SQLite 的表结构，以及数据库行和 records.py 记录之间的转换。

五张表：
- drafts            Draft（一行一份）
- draft_versions    Draft 的版本正文，主键 (draft_id, draft_version)
- idempotency_records  防重复提交记录，主键 = 机构 + 主体 + 用例 + key（数据库兜底"同一作用域只能提交一次"）
- audit_events      审计事件：成功审计随 Draft 事务写入；拒绝 / 失败审计单独写入
- draft_id_sequence 只用来分配 Draft ID；AUTOINCREMENT 保证号码回滚后也不重用
时间一律存 ISO 8601 文本并保留时区偏移（例如 2026-12-11T16:00:00+11:00），读回后时区不变。
"""

import json
import sqlite3
from datetime import datetime

from carekind_w8.domain.errors import ErrorCode
from carekind_w8.domain.models import ProgressNoteDraftCreated, TranscriptSourceRef
from carekind_w8.ports.records import (
	AuditEvent,
	DraftRecord,
	DraftVersionRecord,
	IdempotencyRecord,
	IdempotencyScope,
)

SCHEMA_VERSION: int = 1

SCHEMA_SQL: str = """
CREATE TABLE drafts (
	draft_id TEXT PRIMARY KEY,
	organisation_id TEXT NOT NULL,
	source_transcript_id TEXT NOT NULL,
	source_transcript_version INTEGER NOT NULL CHECK (source_transcript_version >= 1),
	source_task_id TEXT NOT NULL,
	source_resident_id TEXT NOT NULL,
	status TEXT NOT NULL CHECK (status = 'draft'),
	review_required INTEGER NOT NULL CHECK (review_required = 1),
	current_version INTEGER NOT NULL CHECK (current_version >= 1),
	created_by TEXT NOT NULL,
	created_at TEXT NOT NULL,
	-- 每份 Draft 必须有它的当前版本；在 COMMIT 时才检查，因为 Draft 和版本是同一个事务里先后插入的
	FOREIGN KEY (draft_id, current_version) REFERENCES draft_versions (draft_id, draft_version)
		DEFERRABLE INITIALLY DEFERRED
);
CREATE TABLE draft_versions (
	draft_id TEXT NOT NULL REFERENCES drafts (draft_id) DEFERRABLE INITIALLY DEFERRED,
	draft_version INTEGER NOT NULL CHECK (draft_version >= 1),
	body TEXT NOT NULL,
	created_by TEXT NOT NULL,
	created_at TEXT NOT NULL,
	PRIMARY KEY (draft_id, draft_version)
);
CREATE TABLE idempotency_records (
	organisation_id TEXT NOT NULL,
	principal_id TEXT NOT NULL,
	use_case TEXT NOT NULL,
	idempotency_key TEXT NOT NULL,
	request_fingerprint TEXT NOT NULL,
	result_draft_id TEXT NOT NULL REFERENCES drafts (draft_id) DEFERRABLE INITIALLY DEFERRED,
	result_draft_version INTEGER NOT NULL,
	result_status TEXT NOT NULL CHECK (result_status = 'draft'),
	result_review_required INTEGER NOT NULL CHECK (result_review_required = 1),
	result_transcript_id TEXT NOT NULL,
	result_transcript_version INTEGER NOT NULL,
	result_task_id TEXT NOT NULL,
	result_resident_id TEXT NOT NULL,
	result_created_by TEXT NOT NULL,
	result_created_at TEXT NOT NULL,
	PRIMARY KEY (organisation_id, principal_id, use_case, idempotency_key)
);
CREATE TABLE audit_events (
	audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
	request_id TEXT NOT NULL,
	occurred_at TEXT NOT NULL,
	organisation_id TEXT NOT NULL,
	principal_id TEXT NOT NULL,
	use_case TEXT NOT NULL,
	outcome TEXT NOT NULL CHECK (outcome IN ('allowed', 'denied', 'failed')),
	error_code TEXT,
	-- 资源 ID 的有序列表，存成 JSON 数组文本
	resource_ids TEXT NOT NULL CHECK (json_valid(resource_ids)),
	CHECK ((outcome = 'allowed') = (error_code IS NULL))
);
CREATE TABLE draft_id_sequence (
	sequence_number INTEGER PRIMARY KEY AUTOINCREMENT
);
"""

DRAFT_COLUMNS: str = (
	"draft_id, organisation_id, source_transcript_id, source_transcript_version, source_task_id, source_resident_id, "
	"status, review_required, current_version, created_by, created_at"
)
VERSION_COLUMNS: str = "draft_id, draft_version, body, created_by, created_at"
IDEMPOTENCY_COLUMNS: str = (
	"organisation_id, principal_id, use_case, idempotency_key, request_fingerprint, result_draft_id, result_draft_version, "
	"result_status, result_review_required, result_transcript_id, result_transcript_version, result_task_id, "
	"result_resident_id, result_created_by, result_created_at"
)
AUDIT_COLUMNS: str = "request_id, occurred_at, organisation_id, principal_id, use_case, outcome, error_code, resource_ids"


def placeholders(columns: str) -> str:
	return ", ".join("?" for _ in columns.split(","))


def moment(text: str) -> datetime:
	return datetime.fromisoformat(text)


# ---- 记录 → 行（参数化 SQL 的参数） ----

def draft_row(draft: DraftRecord) -> tuple[object, ...]:
	source = draft.source
	return (
		draft.draft_id, draft.organisation_id, source.transcript_id, source.transcript_version, source.task_id,
		source.resident_id, draft.status, int(draft.review_required), draft.current_version, draft.created_by,
		draft.created_at.isoformat(),
	)


def version_row(version: DraftVersionRecord) -> tuple[object, ...]:
	return (version.draft_id, version.draft_version, version.body, version.created_by, version.created_at.isoformat())


def idempotency_row(record: IdempotencyRecord) -> tuple[object, ...]:
	scope, result = record.scope, record.result
	return (
		scope.organisation_id, scope.principal_id, scope.use_case, scope.idempotency_key, record.request_fingerprint,
		result.draft_id, result.draft_version, result.status, int(result.review_required), result.source.transcript_id,
		result.source.transcript_version, result.source.task_id, result.source.resident_id, result.created_by,
		result.created_at.isoformat(),
	)


def audit_row(event: AuditEvent) -> tuple[object, ...]:
	return (
		event.request_id, event.occurred_at.isoformat(), event.organisation_id, event.principal_id, event.use_case,
		event.outcome, None if event.error_code is None else event.error_code.value, json.dumps(list(event.resource_ids)),
	)


# ---- 行 → 记录 ----

def draft_from_row(row: sqlite3.Row) -> DraftRecord:
	source = TranscriptSourceRef(
		row["source_transcript_id"], row["source_transcript_version"], row["source_task_id"], row["source_resident_id"],
	)
	return DraftRecord(
		row["draft_id"], row["organisation_id"], source, row["status"], bool(row["review_required"]),
		row["current_version"], row["created_by"], moment(row["created_at"]),
	)


def version_from_row(row: sqlite3.Row) -> DraftVersionRecord:
	return DraftVersionRecord(row["draft_id"], row["draft_version"], row["body"], row["created_by"], moment(row["created_at"]))


def idempotency_from_row(row: sqlite3.Row) -> IdempotencyRecord:
	scope = IdempotencyScope(row["organisation_id"], row["principal_id"], row["use_case"], row["idempotency_key"])
	source = TranscriptSourceRef(
		row["result_transcript_id"], row["result_transcript_version"], row["result_task_id"], row["result_resident_id"],
	)
	result = ProgressNoteDraftCreated(
		row["result_draft_id"], row["result_draft_version"], row["result_status"], bool(row["result_review_required"]),
		source, row["result_created_by"], moment(row["result_created_at"]), False,
	)
	return IdempotencyRecord(scope, row["request_fingerprint"], result)


def audit_from_row(row: sqlite3.Row) -> AuditEvent:
	error_code = None if row["error_code"] is None else ErrorCode(row["error_code"])
	return AuditEvent(
		row["request_id"], moment(row["occurred_at"]), row["organisation_id"], row["principal_id"], row["use_case"],
		row["outcome"], error_code, tuple(json.loads(row["resource_ids"])),
	)
