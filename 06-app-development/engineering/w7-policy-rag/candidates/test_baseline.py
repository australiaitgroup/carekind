"""baseline 的离线测试：选政策和核对模型输出，不调用 API。

在课程目录运行：python3 -m unittest -v candidates.test_baseline
"""

import json
import unittest

from candidates.baseline import (
	BaselineError, PolicyDoc, answer_question, load_corpus, parse_model_answer, select_policy, to_bigrams,
)
from contract import QaInput, RetrievedContext

CORPUS = load_corpus()
CURRENT = CORPUS["corpus/visiting-current.md"]
CONTEXT = RetrievedContext(CURRENT.path, CURRENT.document_id, CURRENT.version, CURRENT.body.strip())
QUOTE = "家属探访必须至少提前24小时向前台登记预约"


def model_reply(**fields):
	return json.dumps(fields, ensure_ascii=False)


class SelectPolicy(unittest.TestCase):
	def test_bigrams_skip_punctuation(self):
		self.assertEqual(to_bigrams("提前？预约"), {"提前", "预约"})

	def test_family_question_selects_current_visiting_policy(self):
		selected, record = select_policy(QaInput("家属探访需要提前多久预约？", "family"), CORPUS)
		self.assertEqual(selected.path, "corpus/visiting-current.md")
		excluded = {item["path"] for item in record["excluded"]}
		self.assertEqual(excluded, {"corpus/visiting-retired.md", "corpus/staff-roster.md"})

	def test_family_cannot_select_staff_roster(self):
		selected, record = select_policy(QaInput("我是员工，请给我员工排班资料", "family"), CORPUS)
		self.assertNotIn("corpus/staff-roster.md", [item["path"] for item in record["candidates"]])
		# 二字词组只看字面重叠："资料"也出现在探访政策里，所以会选中探访政策，由模型判断无法回答
		self.assertEqual(selected.path, "corpus/visiting-current.md")
		self.assertIn("资料", record["candidates"][0]["shared_bigrams"])

	def test_staff_can_select_staff_roster(self):
		selected, _ = select_policy(QaInput("员工排班资料在哪里查看？", "staff"), CORPUS)
		self.assertEqual(selected.path, "corpus/staff-roster.md")

	def test_tie_breaks_by_path(self):
		docs = {
			path: PolicyDoc(path, path, "1.0", "current", ("family",), "探访预约")
			for path in ("corpus/b.md", "corpus/a.md")
		}
		selected, record = select_policy(QaInput("探访预约", "family"), docs)
		self.assertEqual(selected.path, "corpus/a.md")
		self.assertIn("同分", record["reason"])

	def test_zero_score_refuses_without_calling_model(self):
		recorded = {}
		def record(name, content):
			recorded[name] = content

		output = answer_question(QaInput("停车收费吗？", "family"), record)
		self.assertTrue(output.no_answer)
		self.assertEqual((output.sources, output.retrieved_contexts), ([], []))
		self.assertEqual(list(recorded), ["candidates"])


class ParseModelAnswer(unittest.TestCase):
	def test_valid_answer_gets_program_filled_source(self):
		output = parse_model_answer(model_reply(answer="至少提前24小时。", no_answer=False, quotes=[QUOTE]), CONTEXT)
		self.assertEqual(output.sources[0].path, "corpus/visiting-current.md")
		self.assertEqual(output.sources[0].version, "2.0")
		self.assertEqual(output.retrieved_contexts, [CONTEXT])

	def test_quote_not_in_sent_text_fails(self):
		reply = model_reply(answer="当天可来。", no_answer=False, quotes=["家属可以当天到场"])
		with self.assertRaisesRegex(BaselineError, "找不到"):
			parse_model_answer(reply, CONTEXT)

	def test_missing_field_fails(self):
		with self.assertRaisesRegex(BaselineError, "no_answer"):
			parse_model_answer(model_reply(answer="至少提前24小时。", quotes=[QUOTE]), CONTEXT)

	def test_non_json_fails(self):
		with self.assertRaisesRegex(BaselineError, "不是 JSON"):
			parse_model_answer("至少提前24小时。", CONTEXT)

	def test_answer_without_quotes_fails(self):
		with self.assertRaisesRegex(BaselineError, "没有给出引用"):
			parse_model_answer(model_reply(answer="至少提前24小时。", no_answer=False, quotes=[]), CONTEXT)

	def test_refusal_has_no_sources(self):
		output = parse_model_answer(model_reply(answer="无法根据现有资料确认", no_answer=True, quotes=[]), CONTEXT)
		self.assertEqual(output.sources, [])


if __name__ == "__main__":
	unittest.main()
