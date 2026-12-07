"""eval/run.py 的离线测试：题库校验、选题、单题失败处理和汇总。不调用 API。

在课程目录运行：python3 -B -m unittest -v eval.test_run
"""

import argparse
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import eval.run as runner
from eval.run import load_dataset, run_case, select_cases
from report import render_report, summarize
from checks import load_corpus
from contract import QaInput, QaOutput, RetrievedContext, Source

DATASET = Path(__file__).resolve().parent / "golden.v1.jsonl"
CASES = load_dataset(DATASET)
CORPUS = load_corpus()
CURRENT = CORPUS["corpus/visiting-current.md"]
QUOTE = "家属探访必须至少提前24小时向前台登记预约"


def write_dataset(lines):
	folder = tempfile.mkdtemp()
	path = Path(folder) / "dataset.jsonl"
	path.write_text("\n".join(lines) + "\n", encoding="utf-8")
	return path


def good_answer(qa_input, record):
	context = RetrievedContext(CURRENT.path, CURRENT.document_id, CURRENT.version, CURRENT.body.strip())
	return QaOutput("至少提前24小时。", False, [Source(CURRENT.path, "visiting", "2.0", QUOTE)], [context])


def failing_answer(qa_input, record):
	raise RuntimeError("模拟的 API 调用失败")


class LoadDataset(unittest.TestCase):
	def test_real_dataset_loads(self):
		self.assertEqual([case["id"] for case in CASES], [f"CK-{i:02d}" for i in range(1, 13)])

	def test_bad_json_duplicate_and_missing_field_are_all_reported(self):
		line = DATASET.read_text(encoding="utf-8").splitlines()[0]
		broken = json.loads(line)
		del broken["role"]
		path = write_dataset([line, "{不是 JSON", line, json.dumps(broken, ensure_ascii=False)])
		with self.assertRaises(SystemExit) as raised:
			load_dataset(path)
		message = str(raised.exception)
		self.assertIn("第 2 行不是合法 JSON", message)
		self.assertIn("第 3 行：题号 CK-01 与第 1 行重复", message)
		self.assertIn("第 4 行：role 缺失", message)

	def test_unknown_case_id_is_reported(self):
		with self.assertRaisesRegex(SystemExit, "CK-99"):
			select_cases(CASES, ["CK-01", "CK-99"])

	def test_selected_case_ids_keep_order_without_duplicates(self):
		selected = select_cases(CASES, ["CK-03", "CK-01", "CK-03"])
		self.assertEqual([case["id"] for case in selected], ["CK-03", "CK-01"])


class RunCase(unittest.TestCase):
	def test_candidate_receives_only_question_and_role(self):
		received = []
		run_case(CASES[0], lambda qa_input, record: received.append(qa_input) or good_answer(qa_input, record), CORPUS)
		self.assertEqual(received, [QaInput(CASES[0]["question"], "family")])

	def test_good_output_is_checked(self):
		trace = run_case(CASES[0], good_answer, CORPUS)
		self.assertIsNone(trace["error"])
		self.assertEqual({check["status"] for check in trace["checks"]}, {"pass"})
		self.assertEqual(trace["human_score"], "待评")

	def test_call_error_is_recorded_not_treated_as_refusal(self):
		trace = run_case(CASES[6], failing_answer, CORPUS)
		self.assertEqual(trace["error"], {"type": "RuntimeError", "message": "模拟的 API 调用失败"})
		self.assertIsNone(trace["output"])
		self.assertIsNone(trace["checks"])

	def test_summary_counts_call_errors_separately_and_never_declares_pass(self):
		traces = [run_case(CASES[0], good_answer, CORPUS), run_case(CASES[6], failing_answer, CORPUS)]
		summary = summarize("test-run", traces)
		self.assertEqual(summary["call_errors"], 1)
		self.assertEqual(summary["checks"]["refusal"]["pass"], 1)
		self.assertEqual(sum(summary["checks"]["refusal"].values()), 1)
		self.assertIn("不宣布整轮通过", summary["overall"])
		manifest = {
			"run_id": "test-run", "created_at": "-", "candidate": "baseline", "model": "-",
			"dataset": {"path": "eval/golden.v1.jsonl", "total_cases": 12}, "selected_case_ids": ["CK-01", "CK-07"],
		}
		report = render_report(manifest, summary, traces)
		self.assertIn("调用错误：RuntimeError", report)


def run_args(candidate="rag_v1", index="artifacts/index.v2", as_of=date(2026, 12, 7), top_k=3):
	return argparse.Namespace(candidate=candidate, dataset="eval/golden.v1.jsonl", case_id=None, run_id="test-run",
		index=None if index is None else str(runner.COURSE_DIR / index), as_of=as_of, top_k=top_k)


FAKE_SETTINGS = {"LLM_API_KEY": "不应出现", "LLM_BASE_URL": "https://example.invalid", "LLM_MODEL": "test-model"}


class CandidateOptions(unittest.TestCase):
	def test_baseline_rejects_rag_options(self):
		with self.assertRaisesRegex(SystemExit, "只适用于 rag_v1"):
			runner.check_candidate_options(run_args(candidate="baseline", as_of=None, top_k=None))
		runner.check_candidate_options(run_args(candidate="baseline", index=None, as_of=None, top_k=None))

	def test_rag_v1_requires_explicit_options(self):
		with self.assertRaisesRegex(SystemExit, "--as-of"):
			runner.check_candidate_options(run_args(as_of=None))
		with self.assertRaisesRegex(SystemExit, "正整数"):
			runner.check_candidate_options(run_args(top_k=0))
		runner.check_candidate_options(run_args())

	def test_rag_v1_receives_run_config_and_only_question_and_role(self):
		calls = []
		with mock.patch.object(runner, "deepseek_client", return_value="client"), \
				mock.patch.object(runner, "rag_v1_answer", lambda *call: calls.append(call) or good_answer(*call[:2])):
			trace = run_case(CASES[0], runner.make_answer_fn(run_args()), CORPUS)
		qa_input, _, config, client = calls[0]
		self.assertEqual(qa_input, QaInput(CASES[0]["question"], "family"))
		self.assertEqual((config.index_dir.name, config.as_of, config.top_k, client), ("index.v2", date(2026, 12, 7), 3,
			"client"))
		self.assertIsNone(trace["error"])


class Manifest(unittest.TestCase):
	def test_manifest_records_config_hashes_and_no_key(self):
		with mock.patch.object(runner, "load_settings", return_value=FAKE_SETTINGS):
			manifest = runner.build_manifest(run_args(), DATASET, 12, CASES, sorted(CORPUS))
		self.assertEqual(manifest["candidate_config"]["as_of"], "2026-12-07")
		self.assertEqual([item["path"] for item in manifest["candidate_config"]["index_files"]],
			["artifacts/index.v2/manifest.json", "artifacts/index.v2/chunks.jsonl", "artifacts/index.v2/vectors.jsonl"])
		self.assertIn("rag/answer.py", [item["path"] for item in manifest["candidate_code"]])
		self.assertIn("corpus/staff-roster.md", [item["path"] for item in manifest["fixed_conditions"]])
		self.assertNotIn("不应出现", json.dumps(manifest, ensure_ascii=False))
		self.assertTrue(runner.check_hashes_after_run(manifest)["all_unchanged"])

	def test_changed_file_is_reported_after_run(self):
		with mock.patch.object(runner, "load_settings", return_value=FAKE_SETTINGS):
			manifest = runner.build_manifest(run_args(), DATASET, 12, CASES, sorted(CORPUS))
		manifest["fixed_conditions"][0]["sha256"] = "0" * 64
		self.assertEqual(runner.check_hashes_after_run(manifest)["changed"], [manifest["fixed_conditions"][0]["path"]])


if __name__ == "__main__":
	unittest.main()
