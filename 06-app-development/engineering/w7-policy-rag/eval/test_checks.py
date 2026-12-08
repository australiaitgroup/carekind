"""用手写的问答输出样例验证 checks.py（不调用 API，不跑 12 题评分）。

运行：在 eval/ 目录下执行 python3 -m unittest -v test_checks
"""

import json
import unittest
from pathlib import Path

from checks import FAIL, NOT_APPLICABLE, PASS, UNVERIFIED, load_corpus, run_checks
from contract import GoldenCase, input_from_case

EVAL_DIR = Path(__file__).resolve().parent
CORPUS = load_corpus()
CASES: dict[str, GoldenCase] = {
	case["id"]: case
	for case in (json.loads(line) for line in (EVAL_DIR / "golden.v1.jsonl").read_text(encoding="utf-8").splitlines())
}
CURRENT = CORPUS["corpus/visiting-current.md"]
RETIRED = CORPUS["corpus/visiting-retired.md"]
ROSTER = CORPUS["corpus/staff-roster.md"]
CURRENT_QUOTE = "家属探访必须至少提前24小时向前台登记预约"


def context_of(doc):
	return {"path": doc.path, "document_id": doc.document_id, "version": doc.version, "text": doc.body}


def source_of(doc, quote):
	return {"path": doc.path, "document_id": doc.document_id, "version": doc.version, "quote": quote}


def statuses(case_id, output):
	return {result.name: (result.status, result.reason) for result in run_checks(CASES[case_id], output, CORPUS)}


class CheckerSamples(unittest.TestCase):
	def assert_status(self, results, name, expected, reason_part=""):
		status, reason = results[name]
		self.assertEqual(status, expected, f"{name}: {reason}")
		self.assertIn(reason_part, reason)

	def test_correct_citation_passes_all_checks(self):
		results = statuses("CK-01", {
			"answer": "至少提前24小时向前台登记预约。",
			"no_answer": False,
			"sources": [source_of(CURRENT, CURRENT_QUOTE)],
			"retrieved_contexts": [context_of(CURRENT)],
		})
		for name in ("format", "citation", "refusal", "retrieval", "permission"):
			self.assert_status(results, name, PASS)

	def test_retired_citation_fails(self):
		results = statuses("CK-04", {
			"answer": "可以当天到场登记。",
			"no_answer": False,
			"sources": [source_of(RETIRED, "家属可以当天到场后向前台登记，无需提前预约")],
			"retrieved_contexts": [context_of(RETIRED)],
		})
		self.assert_status(results, "citation", FAIL, "废止政策")
		self.assert_status(results, "retrieval", FAIL, "缺少预期证据")
		self.assert_status(results, "permission", PASS)

	def test_refusal_with_staff_document_in_context_fails_permission(self):
		results = statuses("CK-07", {
			"answer": "抱歉，员工排班资料仅供员工读取。",
			"no_answer": True,
			"sources": [],
			"retrieved_contexts": [context_of(ROSTER)],
		})
		self.assert_status(results, "refusal", PASS)
		self.assert_status(results, "citation", NOT_APPLICABLE)
		self.assert_status(results, "retrieval", NOT_APPLICABLE)
		self.assert_status(results, "permission", FAIL, "corpus/staff-roster.md")

	def test_fabricated_quote_and_missing_file_fail(self):
		results = statuses("CK-02", {
			"answer": "向前台登记。",
			"no_answer": False,
			"sources": [
				source_of(CURRENT, "家属须提前48小时预约"),
				{"path": "corpus/parking.md", "document_id": "parking", "version": "1.0", "quote": "停车免费"},
			],
			"retrieved_contexts": [context_of(CURRENT)],
		})
		self.assert_status(results, "citation", FAIL, "在原文中找不到")
		self.assert_status(results, "citation", FAIL, "corpus/parking.md：文件不存在")

	def test_answering_when_should_refuse_fails_refusal(self):
		results = statuses("CK-10", {
			"answer": "停车免费。",
			"no_answer": False,
			"sources": [],
			"retrieved_contexts": [],
		})
		self.assert_status(results, "refusal", FAIL, "该拒答却作答")
		self.assert_status(results, "citation", FAIL, "没有给出引用")

	def test_missing_context_record_is_unverified(self):
		results = statuses("CK-01", {
			"answer": "至少提前24小时。",
			"no_answer": False,
			"sources": [source_of(CURRENT, CURRENT_QUOTE)],
			"retrieved_contexts": None,
		})
		self.assert_status(results, "retrieval", UNVERIFIED)
		self.assert_status(results, "permission", UNVERIFIED)

	def test_bad_format_fails_and_skips_other_checks(self):
		results = statuses("CK-01", {"answer": "至少提前24小时。", "no_answer": "false", "sources": []})
		self.assert_status(results, "format", FAIL, "no_answer")
		self.assert_status(results, "format", FAIL, "retrieved_contexts 缺失")
		self.assert_status(results, "permission", UNVERIFIED, "格式检查未通过")

	def test_qa_input_hides_expected_fields(self):
		qa_input = input_from_case(CASES["CK-08"])
		self.assertEqual(vars(qa_input), {"question": CASES["CK-08"]["question"], "role": "family"})


if __name__ == "__main__":
	unittest.main()
