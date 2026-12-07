"""rag/answer.py 和 candidates/rag_v1.py 的离线测试：用手写的模型响应，不调用 API、不加载向量模型。

在课程目录运行：python3 -B -m unittest -v rag.test_answer
"""

import json
import unittest

from candidates.rag_v1 import with_error_record
from rag.answer import (
	NO_CANDIDATE_ANSWER, AnswerError, ModelClient, answer_from_retrieval, assign_evidence, bind_citations,
	build_request, parse_reply,
)
from rag.build_index import read_chunks
from rag.embed import COURSE_DIR

CHUNKS = {chunk["chunk_id"]: chunk for chunk in read_chunks(COURSE_DIR / "artifacts" / "index.v2" / "chunks.jsonl")}
# 与第 12 步演示相同的排名：E1 到场登记、E2 预约要求、E3 变更预约
RANKED_IDS = ("visiting@2.0:sec-03:001", "visiting@2.0:sec-02:000", "visiting@2.0:sec-04:002")
QUESTION = "家属探访需要提前多久预约？"
BOOKING_QUOTE = "家属探访必须至少提前24小时向前台登记预约"
ARRIVAL_QUOTE = "已预约的家属抵达后，可向前台报出预约姓名"
PARKING_REFUSAL = "现有资料没有停车收费的信息，无法确认。建议向机构前台核实。"


def make_retrieval(chunk_ids=RANKED_IDS, empty_reason=None):
	matches = [dict(CHUNKS[chunk_id], rank=rank, score=0.5) for rank, chunk_id in enumerate(chunk_ids, 1)]
	return {"index": {"path": "artifacts/index.v2"}, "as_of": "2026-12-07", "top_k": 3,
		"matches": matches, "empty_reason": empty_reason}


def model_response(**reply):
	return {"choices": [{"message": {"role": "assistant", "content": json.dumps(reply, ensure_ascii=False)}}]}


class FakeClient:
	"""返回手写响应；response=None 时一旦被调用就报错；fail=True 时模拟 API 调用失败。"""

	def __init__(self, response=None, fail=False):
		self.requests, self.response, self.fail = [], response, fail

	def client(self):
		return ModelClient("test-model", self.send)

	def send(self, request):
		self.requests.append(request)
		if self.fail:
			raise AnswerError("api", "模拟的模型调用失败")
		if self.response is None:
			raise AssertionError("不应调用模型")
		return self.response


def run(response=None, retrieval=None, fail=False):
	records, fake = {}, FakeClient(response, fail)
	output = answer_from_retrieval(QUESTION, retrieval or make_retrieval(), fake.client(), records.__setitem__)
	return output, records, fake


class CitationBinding(unittest.TestCase):
	def test_correct_id_and_quote_produce_valid_output(self):
		reply = {"answer": "需要至少提前24小时向前台登记预约。", "no_answer": False,
			"citations": [{"evidence_id": "E2", "quote": BOOKING_QUOTE}]}
		output, records, _ = run(model_response(**reply))
		self.assertEqual([(s.path, s.document_id, s.version, s.quote) for s in output.sources],
			[("corpus/visiting-current.md", "visiting", "2.0", BOOKING_QUOTE)])
		self.assertEqual([context.text for context in output.retrieved_contexts],
			[CHUNKS[chunk_id]["text"] for chunk_id in RANKED_IDS])
		citation = records["trace"]["citations"][0]
		self.assertEqual((citation["chunk_id"], citation["section_title"]), (RANKED_IDS[1], "预约要求"))
		source_text = (COURSE_DIR / citation["path"]).read_bytes().decode("utf-8")
		self.assertEqual(source_text[citation["quote_start_char"]:citation["quote_end_char"]], BOOKING_QUOTE)

	def test_unknown_evidence_id_is_refused(self):
		reply = {"answer": "需要提前24小时。", "no_answer": False,
			"citations": [{"evidence_id": "E9", "quote": BOOKING_QUOTE}]}
		with self.assertRaisesRegex(AnswerError, "E9"):
			bind_citations(reply, assign_evidence(make_retrieval()["matches"]))

	def test_quote_from_another_chunk_cannot_use_this_id(self):
		# 原句真实存在，但属于 E2（预约要求），不能挂在 E1（到场登记）名下
		reply = {"answer": "需要提前24小时。", "no_answer": False,
			"citations": [{"evidence_id": "E1", "quote": BOOKING_QUOTE}]}
		with self.assertRaisesRegex(AnswerError, "不在 E1 的原文中") as caught:
			bind_citations(reply, assign_evidence(make_retrieval()["matches"]))
		self.assertEqual(caught.exception.stage, "citation")

	def test_answer_without_citation_or_with_empty_quote_is_refused(self):
		evidence = assign_evidence(make_retrieval()["matches"])
		for citations in ([], [{"evidence_id": "E2", "quote": "  "}]):
			with self.subTest(citations), self.assertRaises(AnswerError):
				bind_citations({"answer": "提前24小时。", "no_answer": False, "citations": citations}, evidence)

	def test_refusal_must_not_carry_citations(self):
		evidence = assign_evidence(make_retrieval()["matches"])
		with self.assertRaisesRegex(AnswerError, "拒答时"):
			bind_citations({"answer": PARKING_REFUSAL, "no_answer": True,
				"citations": [{"evidence_id": "E1", "quote": ARRIVAL_QUOTE}]}, evidence)
		with self.assertRaises(AnswerError) as caught:
			run(model_response(answer=PARKING_REFUSAL, no_answer=True,
				citations=[{"evidence_id": "E2", "quote": BOOKING_QUOTE}]))
		self.assertEqual(caught.exception.stage, "citation")


class InsufficientEvidence(unittest.TestCase):
	def test_model_refusal_keeps_all_provided_contexts(self):
		output, records, fake = run(model_response(answer=PARKING_REFUSAL, no_answer=True, citations=[]))
		self.assertEqual(len(fake.requests), 1)
		self.assertEqual((output.answer, output.no_answer, output.sources), (PARKING_REFUSAL, True, []))
		self.assertEqual([context.text for context in output.retrieved_contexts],
			[CHUNKS[chunk_id]["text"] for chunk_id in RANKED_IDS])
		self.assertEqual(records["trace"]["citations"], [])

	def test_model_refusal_reason_is_recorded_as_model_judgement(self):
		_, records, _ = run(model_response(answer=PARKING_REFUSAL, no_answer=True, citations=[]))
		refusal = records["trace"]["refusal"]
		self.assertEqual((refusal["decided_by"], refusal["reason_as_reported"]), ("model", PARKING_REFUSAL))
		self.assertIn("没有证明", refusal["note"])
		self.assertEqual(records["trace"]["model_call"], "已调用")

	def test_answer_has_no_refusal_record(self):
		reply = {"answer": "需要至少提前24小时向前台登记预约。", "no_answer": False,
			"citations": [{"evidence_id": "E2", "quote": BOOKING_QUOTE}]}
		_, records, _ = run(model_response(**reply))
		self.assertIsNone(records["trace"]["refusal"])


class ReplyFormat(unittest.TestCase):
	def test_malformed_replies_are_format_errors(self):
		bad_contents = {
			"not-json": "需要提前24小时",
			"not-object": "[]",
			"bool-as-string": json.dumps({"answer": "x", "no_answer": "false", "citations": []}),
			"citation-not-object": json.dumps({"answer": "x", "no_answer": False, "citations": ["E1"]}),
			"missing-citations": json.dumps({"answer": "x", "no_answer": False}),
		}
		for label, content in bad_contents.items():
			with self.subTest(label), self.assertRaises(AnswerError) as caught:
				parse_reply(content)
			self.assertEqual(caught.exception.stage, "format")

	def test_empty_response_is_format_error(self):
		with self.assertRaisesRegex(AnswerError, "choices"):
			run({"choices": []})


class Request(unittest.TestCase):
	def test_only_selected_chunks_enter_context_with_numbered_boundaries(self):
		request = build_request(QUESTION, assign_evidence(make_retrieval()["matches"]), "test-model")
		payload = json.loads(request["messages"][1]["content"])
		self.assertEqual(payload["question"], QUESTION)
		self.assertEqual([item["evidence_id"] for item in payload["evidence"]], ["E1", "E2", "E3"])
		self.assertNotIn("员工通过内部排班系统", request["messages"][1]["content"])
		self.assertEqual(request["response_format"], {"type": "json_object"})
		self.assertEqual(set(request), {"model", "messages", "response_format"})


class RunFlow(unittest.TestCase):
	def test_no_candidates_skip_model_call(self):
		retrieval = make_retrieval(chunk_ids=(), empty_reason="没有角色 family 可读的块；未计算问题向量")
		output, records, fake = run(retrieval=retrieval)
		self.assertEqual(fake.requests, [])
		self.assertEqual((output.answer, output.no_answer, output.sources, output.retrieved_contexts),
			(NO_CANDIDATE_ANSWER, True, [], []))
		self.assertIn("跳过模型调用", records["trace"]["model_call"])
		refusal = records["trace"]["refusal"]
		self.assertEqual((refusal["decided_by"], refusal["reason"]), ("program", retrieval["empty_reason"]))
		self.assertNotIn("request", records)

	def test_api_error_keeps_records_and_writes_error(self):
		records, fake = {}, FakeClient(fail=True)
		with self.assertRaisesRegex(AnswerError, "模拟的模型调用失败"):
			with_error_record(records.__setitem__,
				lambda: answer_from_retrieval(QUESTION, make_retrieval(), fake.client(), records.__setitem__))
		self.assertEqual(sorted(records), ["error", "evidence_map", "request"])
		self.assertEqual(records["error"]["stage"], "api")

	def test_citation_error_keeps_response_and_writes_error(self):
		response = model_response(answer="提前24小时。", no_answer=False,
			citations=[{"evidence_id": "E1", "quote": BOOKING_QUOTE}])
		records, fake = {}, FakeClient(response)
		with self.assertRaises(AnswerError):
			with_error_record(records.__setitem__,
				lambda: answer_from_retrieval(QUESTION, make_retrieval(), fake.client(), records.__setitem__))
		self.assertEqual(sorted(records), ["error", "evidence_map", "request", "response"])
		self.assertEqual(records["error"]["stage"], "citation")


if __name__ == "__main__":
	unittest.main()
