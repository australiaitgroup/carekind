"""第 04 步：数据契约（domain/models.py、domain/errors.py）的测试。

只验证输入能否通过校验、错误代码能否区分、输出能否转成 JSON、domain 能否独立导入。
不验证权限、数据查询、转录确认判断或 Draft 保存，这些业务逻辑还没有实现。
示例 ID 取自第 03 步的 fixtures；这里手工构造对象，不读取 fixtures。
在 W8 目录运行：.venv/bin/python -m unittest discover -s tests -v
"""

import ast
import json
import subprocess
import sys
import unittest
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from carekind_w8.domain import models as m
from carekind_w8.domain.errors import ERROR_RULES, ContractError, ErrorCode

DOMAIN_DIR: Path = Path(m.__file__).resolve().parent
AEDT = timezone(timedelta(hours=11))

STAFF_A1 = m.Principal(
	principal_id="STAFF-A1",
	role="staff",
	scope=m.Scope(
		organisation_id="ORG-A",
		shift_assignments=(m.ShiftAssignmentScope("SHIFT-A-AM", ("RES-A01", "RES-A02")),),
	),
)
VALID_DRAFT_REQUEST: dict[str, object] = {
	"resident_id": "RES-A01",
	"task_id": "TASK-A01",
	"transcript_id": "TR-A01",
	"expected_transcript_version": 1,
	"idempotency_key": "idem-A1-TR-A01-0001",
}


def imported_modules(path: Path) -> list[str]:
	modules: list[str] = []
	for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
		if isinstance(node, ast.Import):
			modules += [alias.name for alias in node.names]
		elif isinstance(node, ast.ImportFrom):
			modules.append(node.module or "")
	return modules


def draft_request(**changes: object) -> dict[str, object]:
	return {**VALID_DRAFT_REQUEST, **changes}


class ValidInputTest(unittest.TestCase):
	def test_four_valid_inputs_parse(self) -> None:
		self.assertEqual(m.parse_get_resident_context_input({"resident_id": "RES-A01"}).resident_id, "RES-A01")
		self.assertEqual(m.parse_get_shift_tasks_input({"shift_id": "SHIFT-A-AM"}).shift_id, "SHIFT-A-AM")
		search = m.parse_search_policy_input({"question": "家属探访需要提前多久预约？", "as_of": "2026-12-07", "top_k": 3})
		self.assertEqual((search.as_of, search.top_k), (date(2026, 12, 7), 3))
		draft = m.parse_create_progress_note_draft_input(draft_request())
		self.assertEqual(draft.expected_transcript_version, 1)

	def test_principals_from_fixture_shapes(self) -> None:
		family = m.Principal("FAMILY-A01", "family", m.Scope("ORG-A", related_resident_ids=("RES-A01",)))
		self.assertEqual(m.policy_role_for(family), "family")
		self.assertEqual(m.policy_role_for(STAFF_A1), "staff")

	def test_top_k_bounds_are_inclusive(self) -> None:
		for top_k in (m.TOP_K_MIN, m.TOP_K_MAX):
			m.SearchPolicyInput(question="探访", as_of=date(2026, 12, 11), top_k=top_k)


class InvalidInputTest(unittest.TestCase):
	def assert_invalid(self, field: str, reason_part: str, action: Callable[[], object]) -> None:
		with self.assertRaises(ContractError) as caught:
			action()
		self.assertIs(caught.exception.code, ErrorCode.INVALID_ARGUMENT)
		self.assertEqual(caught.exception.field, field)
		self.assertIn(reason_part, caught.exception.reason or "")

	def test_empty_and_wrong_type_ids(self) -> None:
		self.assert_invalid("resident_id", "非空", lambda: m.parse_get_resident_context_input({"resident_id": ""}))
		self.assert_invalid("shift_id", "非空", lambda: m.parse_get_shift_tasks_input({"shift_id": 7}))
		self.assert_invalid("task_id", "格式", lambda: m.parse_create_progress_note_draft_input(
			draft_request(task_id=" TASK-A01")))

	def test_invalid_dates(self) -> None:
		for as_of in ("2026-13-01", "2026-02-30", "11/12/2026", "20261211", "2026-12-11T09:00:00+11:00", 20261211):
			with self.subTest(as_of=as_of):
				self.assert_invalid("as_of", "YYYY-MM-DD", lambda: m.parse_search_policy_input(
					{"question": "探访", "as_of": as_of, "top_k": 3}))
		# datetime 是 date 的子类，直接构造时也不能混进来
		self.assert_invalid("as_of", "日期", lambda: m.SearchPolicyInput("探访", datetime(2026, 12, 11, tzinfo=AEDT), 3))

	def test_invalid_top_k(self) -> None:
		for top_k, reason in ((0, "大于等于"), (-1, "大于等于"), (11, "之间"), (True, "整数"), (3.0, "整数"), ("3", "整数")):
			with self.subTest(top_k=top_k):
				self.assert_invalid("top_k", reason, lambda: m.parse_search_policy_input(
					{"question": "探访", "as_of": "2026-12-07", "top_k": top_k}))

	def test_invalid_question(self) -> None:
		self.assert_invalid("question", "非空", lambda: m.parse_search_policy_input(
			{"question": "   ", "as_of": "2026-12-07", "top_k": 3}))
		self.assert_invalid("question", "200", lambda: m.parse_search_policy_input(
			{"question": "问" * 201, "as_of": "2026-12-07", "top_k": 3}))

	def test_bool_is_not_a_version(self) -> None:
		for version, reason in ((True, "整数"), (False, "整数"), (0, "大于等于"), ("1", "整数"), (1.0, "整数")):
			with self.subTest(version=version):
				self.assert_invalid("expected_transcript_version", reason, lambda: m.parse_create_progress_note_draft_input(
					draft_request(expected_transcript_version=version)))

	def test_invalid_idempotency_key(self) -> None:
		for key in ("", "short", "has space 0001", "k" * 129, None):
			with self.subTest(key=key):
				self.assert_invalid("idempotency_key", "", lambda: m.parse_create_progress_note_draft_input(
					draft_request(idempotency_key=key)))

	def test_missing_and_unknown_fields(self) -> None:
		request = draft_request()
		del request["transcript_id"]
		self.assert_invalid("transcript_id", "缺少", lambda: m.parse_create_progress_note_draft_input(request))
		self.assert_invalid("note", "不是这个功能接受的字段", lambda: m.parse_get_shift_tasks_input(
			{"shift_id": "SHIFT-A-AM", "note": "x"}))
		self.assert_invalid("(request)", "对象", lambda: m.parse_get_shift_tasks_input(["SHIFT-A-AM"]))

	def test_identity_cannot_come_from_request(self) -> None:
		for field in ("role", "organisation_id", "actor_id", "principal_id"):
			with self.subTest(field=field):
				self.assert_invalid(field, "可信调用入口", lambda: m.parse_get_resident_context_input(
					{"resident_id": "RES-A01", field: "staff"}))

	def test_review_state_cannot_come_from_request(self) -> None:
		for field, value in (("confirmed", True), ("reviewer", "STAFF-A1"), ("status", "approved")):
			with self.subTest(field=field):
				self.assert_invalid(field, "服务决定", lambda: m.parse_create_progress_note_draft_input(
					draft_request(**{field: value})))

	def test_malformed_principal_is_entry_error_not_caller_error(self) -> None:
		with self.assertRaises(m.InvalidPrincipalError):
			m.Principal("STAFF-A1", "admin", m.Scope("ORG-A"))
		with self.assertRaises(m.InvalidPrincipalError):
			m.Principal("FAMILY-A01", "family", m.Scope("ORG-A", (m.ShiftAssignmentScope("SHIFT-A-AM", ()),)))
		with self.assertRaises(m.InvalidPrincipalError):
			m.Principal("", "staff", m.Scope("ORG-A"))


class ErrorRuleTest(unittest.TestCase):
	REQUIRED_CODES = (
		"INVALID_ARGUMENT", "ACCESS_DENIED", "RESOURCE_UNAVAILABLE", "CONFIRMATION_REQUIRED",
		"VERSION_CONFLICT", "IDEMPOTENCY_CONFLICT", "DEPENDENCY_UNAVAILABLE",
	)

	def test_all_required_codes_have_distinct_rules(self) -> None:
		self.assertEqual(tuple(code.value for code in ErrorCode), self.REQUIRED_CODES)
		self.assertEqual(set(ERROR_RULES), set(ErrorCode))
		messages = [rule.public_message for rule in ERROR_RULES.values()]
		self.assertEqual(len(set(messages)), len(messages))

	def test_only_dependency_failure_is_auto_retryable(self) -> None:
		retryable = {code for code, rule in ERROR_RULES.items() if rule.retryable}
		self.assertEqual(retryable, {ErrorCode.DEPENDENCY_UNAVAILABLE})

	def test_internal_detail_never_reaches_public_output(self) -> None:
		secret = "Traceback ... SELECT text FROM transcripts WHERE id='TR-A02'"
		error = ContractError(ErrorCode.DEPENDENCY_UNAVAILABLE, internal_detail=secret)
		public_text = json.dumps(m.error_response("REQ-0001", error), ensure_ascii=False)
		self.assertNotIn("SELECT", public_text)
		self.assertNotIn("Traceback", public_text)
		self.assertNotIn("SELECT", str(error))
		self.assertEqual(error.internal_detail, secret)

	def test_not_found_and_not_visible_look_the_same(self) -> None:
		missing = ContractError(ErrorCode.RESOURCE_UNAVAILABLE, field="resident_id", internal_detail="RES-A99 不存在")
		hidden = ContractError(ErrorCode.RESOURCE_UNAVAILABLE, field="resident_id", internal_detail="RES-A03 未分配给 STAFF-A1")
		self.assertEqual(missing.to_public_dict(), hidden.to_public_dict())

	def test_invalid_argument_does_not_echo_value(self) -> None:
		with self.assertRaises(ContractError) as caught:
			m.parse_search_policy_input({"question": "探访", "as_of": "not-a-date-RES-A03", "top_k": 3})
		self.assertNotIn("RES-A03", json.dumps(caught.exception.to_public_dict(), ensure_ascii=False))


class JsonOutputTest(unittest.TestCase):
	def test_outputs_convert_to_plain_json(self) -> None:
		hit = m.PolicyHit(
			rank=1, relevance_score=0.6951, text="示例片段", effective_date=None, effective_date_verified=False,
			source=m.PolicySourceRef("visiting", "2.0", "sec-03", "到场登记", "visiting@2.0:sec-03:001",
				"corpus/visiting-current.md", 186, 217),
		)
		result = m.PolicySearchResult(
			policy_role="family", as_of=date(2026, 12, 7), top_k=3, hits=(hit,),
			index=m.PolicyIndexRef("artifacts/index.v2", "0" * 64, "model", "rev"),
			no_match_reason=None, unverified=("visiting@2.0:sec-03:001：未声明 effective_date",),
		)
		data = m.success_response("REQ-0001", result)
		self.assertEqual(json.loads(json.dumps(data, ensure_ascii=False)), data)
		self.assertEqual(data["result"]["as_of"], "2026-12-07")
		self.assertEqual(data["result"]["hits"][0]["source"]["document_version"], "2.0")
		self.assertIsNone(data["result"]["hits"][0]["effective_date"])
		self.assertIsInstance(data["result"]["hits"], list)

	def test_empty_task_list_is_a_normal_result(self) -> None:
		tasks = m.ShiftTasks("SHIFT-A-AM", "示例机构 A 早班", datetime(2026, 12, 11, 7, tzinfo=AEDT),
			datetime(2026, 12, 11, 15, tzinfo=AEDT), ())
		data = m.success_response("REQ-0002", tasks)
		self.assertTrue(data["ok"])
		self.assertEqual(data["result"]["tasks"], [])
		self.assertEqual(data["result"]["starts_at"], "2026-12-11T07:00:00+11:00")

	def test_draft_result_is_always_pending_review(self) -> None:
		source = m.TranscriptSourceRef("TR-A01", 1, "TASK-A01", "RES-A01")
		created = m.ProgressNoteDraftCreated("DRAFT-EXAMPLE-0001", 1, "draft", True, source, "STAFF-A1",
			datetime(2026, 12, 11, 15, 30, tzinfo=AEDT), False)
		data = m.to_json_data(created)
		self.assertEqual((data["status"], data["review_required"], data["draft_version"]), ("draft", True, 1))
		self.assertEqual(data["source"]["transcript_version"], 1)
		for status, review_required in (("approved", True), ("draft", False)):
			with self.subTest(status=status, review_required=review_required), self.assertRaises(ValueError):
				m.ProgressNoteDraftCreated("DRAFT-X", 1, status, review_required, source, "STAFF-A1",
					datetime(2026, 12, 11, 15, 30, tzinfo=AEDT), False)

	def test_effective_date_flag_must_match(self) -> None:
		source = m.PolicySourceRef("visiting", "2.0", "sec-02", "预约要求", "visiting@2.0:sec-02:000", "p", 0, 1)
		with self.assertRaises(ValueError):
			m.PolicyHit(1, 0.5, "示例片段", source, None, True)

	def test_fingerprint_ignores_only_idempotency_key(self) -> None:
		first = m.parse_create_progress_note_draft_input(draft_request())
		retry = m.parse_create_progress_note_draft_input(draft_request(idempotency_key="idem-other-0002"))
		changed = m.parse_create_progress_note_draft_input(draft_request(transcript_id="TR-A02", task_id="TASK-A02"))
		self.assertEqual(first.request_fingerprint(), retry.request_fingerprint())
		self.assertNotEqual(first.request_fingerprint(), changed.request_fingerprint())

	def test_unknown_types_are_rejected(self) -> None:
		with self.assertRaises(TypeError):
			m.to_json_data({"value": object()})


class IndependenceTest(unittest.TestCase):
	STANDARD_LIBRARY = {"collections", "dataclasses", "datetime", "enum", "hashlib", "json", "re", "typing"}

	def test_domain_imports_only_standard_library(self) -> None:
		for path in sorted(DOMAIN_DIR.glob("*.py")):
			for module in imported_modules(path):
				with self.subTest(file=path.name, module=module):
					if module.startswith("carekind_w8"):
						self.assertTrue(module.startswith("carekind_w8.domain"), "domain 只能导入 domain 自己")
					else:
						self.assertIn(module.split(".")[0], self.STANDARD_LIBRARY)

	def test_domain_loads_without_mcp_database_or_w7(self) -> None:
		# 在新的解释器里只导入 domain，然后检查 MCP、SQLite、W7、CLI 都没有被连带加载
		script = (
			"import sys, json\n"
			"from carekind_w8.domain import models, errors\n"
			"models.parse_get_shift_tasks_input({'shift_id': 'SHIFT-A-AM'})\n"
			"bad = ('mcp', 'sqlite3', '_sqlite3', 'rag', 'eval', 'carekind_w8.cli', 'torch', 'sentence_transformers')\n"
			"print(json.dumps(sorted(name for name in sys.modules if name.split('.')[0] in bad or name in bad)))\n"
		)
		completed = subprocess.run([sys.executable, "-I", "-B", "-c", script], capture_output=True, text=True,
			check=True, timeout=60)
		self.assertEqual(json.loads(completed.stdout), [])


if __name__ == "__main__":
	unittest.main()
