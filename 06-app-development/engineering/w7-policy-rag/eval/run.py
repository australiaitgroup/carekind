"""W7 评测运行器：按题库逐题调用候选程序，保存实际输出、耗时和五项自动检查。

候选程序只拿到 question 和 role；expected_* 只留在评测侧。人工评分和整体是否通过不在这里判定。
在课程目录运行：
	python3 -B -m eval.run --candidate baseline --dataset eval/golden.v1.jsonl --case-id CK-01 --run-id eval-smoke-001
	python3 -B -m eval.run --candidate rag_v1 --dataset eval/golden.v1.jsonl --index artifacts/index.v2 \
		--as-of 2026-12-07 --top-k 3 --run-id rag-v1-001
manifest.json 记录候选的运行配置、模型配置、提示词，以及固定条件、候选代码和运行器的哈希；
跑完后重新计算这些哈希，结果写到 hash_check.json。
"""

import argparse
import hashlib
import json
import re
import sys
import time
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Optional

from candidates.baseline import ANSWER_INSTRUCTIONS as BASELINE_INSTRUCTIONS
from candidates.baseline import RUN_ID_PATTERN, RUNS_DIR, answer_question as baseline_answer
from candidates.rag_v1 import RunConfig, answer_question as rag_v1_answer, deepseek_client
from providers.smoke_test import COURSE_DIR, load_settings, save_json
from rag.answer import ANSWER_INSTRUCTIONS as RAG_V1_INSTRUCTIONS

# eval/ 的模块用平铺导入（第 4 步的测试入口在 eval/ 目录内运行），所以把 eval/ 加进搜索路径再导入
sys.path.insert(0, str(COURSE_DIR / "eval"))
from checks import load_corpus, run_checks  # noqa: E402
from contract import ROLES, SOURCE_FIELDS, GoldenCase, QaOutput, input_from_case  # noqa: E402
from report import HUMAN_SCORE_PENDING, render_report, summarize  # noqa: E402

AnswerFn = Callable[..., QaOutput]
# 每个候选的提示词和代码文件（相对课程目录）；代码文件的哈希写进 manifest，方便以后比较
CANDIDATE_PROMPTS: dict[str, str] = {"baseline": BASELINE_INSTRUCTIONS, "rag_v1": RAG_V1_INSTRUCTIONS}
CANDIDATE_FILES: dict[str, tuple[str, ...]] = {
	"baseline": ("candidates/baseline.py",),
	"rag_v1": (
		"candidates/rag_v1.py", "candidates/baseline.py", "rag/answer.py", "rag/retrieve.py", "rag/embed.py",
		"rag/build_index.py", "rag/embedding_config.v2.json",
	),
}
RUNNER_FILES: tuple[str, ...] = ("eval/run.py", "eval/report.py", "providers/smoke_test.py")
FIXED_FILES: tuple[str, ...] = ("eval/contract.py", "eval/checks.py", "eval/rubric.md", "eval/acceptance.md")
INDEX_FILES: tuple[str, ...] = ("manifest.json", "chunks.jsonl", "vectors.jsonl")
FROZEN_V2: Path = COURSE_DIR / "eval" / "frozen.v2.json"
RAG_OPTIONS: tuple[str, ...] = ("index", "as_of", "top_k")
CASE_FIELDS: dict[str, type] = {
	"id": str,
	"category": str,
	"question": str,
	"role": str,
	"expected_behavior": str,
	"expected_answer": str,
	"expected_sources": list,
}
BEHAVIORS: tuple[str, ...] = ("answer", "no_answer")


def _case_problems(case: object, line_no: int) -> list[str]:
	if not isinstance(case, dict):
		return [f"第 {line_no} 行不是 JSON 对象"]
	problems = [
		f"第 {line_no} 行：{field} 缺失或不是 {field_type.__name__}"
		for field, field_type in CASE_FIELDS.items() if not isinstance(case.get(field), field_type)
	]
	if problems:
		return problems
	if case["role"] not in ROLES:
		problems.append(f"第 {line_no} 行：role {case['role']!r} 不在 {', '.join(ROLES)} 中")
	if case["expected_behavior"] not in BEHAVIORS:
		problems.append(f"第 {line_no} 行：expected_behavior {case['expected_behavior']!r} 不是 answer / no_answer")
	for i, source in enumerate(case["expected_sources"]):
		if not isinstance(source, dict) or any(not isinstance(source.get(name), str) for name in SOURCE_FIELDS):
			problems.append(f"第 {line_no} 行：expected_sources[{i}] 缺少 {', '.join(SOURCE_FIELDS)} 或类型不对")
	return problems


def load_dataset(path: Path) -> list[GoldenCase]:
	"""读取并校验 JSONL 题库；有任何问题就列出全部问题后停止。"""
	if not path.is_file():
		raise SystemExit(f"题库不存在：{path}")
	cases, problems, first_seen = [], [], {}
	for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
		try:
			case = json.loads(line)
		except json.JSONDecodeError as error:
			problems.append(f"第 {line_no} 行不是合法 JSON：{error.msg}")
			continue
		case_problems = _case_problems(case, line_no)
		if case_problems:
			problems += case_problems
		elif case["id"] in first_seen:
			problems.append(f"第 {line_no} 行：题号 {case['id']} 与第 {first_seen[case['id']]} 行重复")
		else:
			first_seen[case["id"]] = line_no
			cases.append(case)
	if problems:
		raise SystemExit(f"题库格式错误（{path}）：\n" + "\n".join(f"  - {problem}" for problem in problems))
	if not cases:
		raise SystemExit(f"题库为空：{path}")
	return cases


def select_cases(cases: list[GoldenCase], case_ids: Optional[list[str]]) -> list[GoldenCase]:
	if not case_ids:
		return cases
	by_id = {case["id"]: case for case in cases}
	unknown = [case_id for case_id in case_ids if case_id not in by_id]
	if unknown:
		raise SystemExit(f"题库中没有这些题号：{', '.join(unknown)}（可用：{', '.join(by_id)}）")
	return [by_id[case_id] for case_id in dict.fromkeys(case_ids)]


def run_case(case: GoldenCase, answer_fn: Callable[..., QaOutput], corpus: dict) -> dict:
	"""跑一道题：只把 question 和 role 交给候选程序，再在评测侧对照预期做检查。"""
	qa_input = input_from_case(case)
	candidate_records: dict[str, dict] = {}
	output, error = None, None
	started = time.perf_counter()
	try:
		output = answer_fn(qa_input, lambda name, content: candidate_records.update({name: content}))
	except Exception as caught:
		# 单题失败要记录下来并继续下一题；没有输出就不做检查，不能当成拒答或通过
		error = {"type": type(caught).__name__, "message": str(caught)}
	duration_ms = round((time.perf_counter() - started) * 1000)
	raw_output = None if output is None else asdict(output)
	checks = None if output is None else [asdict(result) for result in run_checks(case, raw_output, corpus)]
	return {
		"case_id": case["id"],
		"category": case["category"],
		"input": asdict(qa_input),
		"expected": {name: case[name] for name in ("expected_behavior", "expected_answer", "expected_sources")},
		"output": raw_output,
		"checks": checks,
		"duration_ms": duration_ms,
		"error": error,
		"candidate_records": candidate_records,
		"human_score": HUMAN_SCORE_PENDING,
	}


def shown_path(path: Path) -> str:
	return (path.relative_to(COURSE_DIR) if path.is_relative_to(COURSE_DIR) else path).as_posix()


def file_hash(path: Path) -> dict:
	return {"path": shown_path(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def hash_list(paths: list[Path]) -> list[dict]:
	return [file_hash(path) for path in paths]


def check_candidate_options(args: argparse.Namespace) -> None:
	"""--index / --as-of / --top-k 只属于 rag_v1，且三者都要显式给出，避免默认值悄悄改变比较条件。"""
	given = [name for name in RAG_OPTIONS if getattr(args, name) is not None]
	if args.candidate != "rag_v1":
		if given:
			raise SystemExit(
				f"--index、--as-of、--top-k 只适用于 rag_v1（候选 {args.candidate} 收到：{', '.join(given)}）")
		return
	missing = [f"--{name.replace('_', '-')}" for name in RAG_OPTIONS if name not in given]
	if missing:
		raise SystemExit(f"rag_v1 需要显式给出：{', '.join(missing)}")
	if args.top_k <= 0:
		raise SystemExit(f"--top-k 必须是正整数：{args.top_k}")
	if not (Path(args.index) / "manifest.json").is_file():
		raise SystemExit(f"找不到索引清单：{Path(args.index) / 'manifest.json'}")


def make_answer_fn(args: argparse.Namespace) -> AnswerFn:
	"""返回 answer(qa_input, record)。rag_v1 的运行配置和模型客户端在这里固定，所有题共用。"""
	if args.candidate == "baseline":
		return baseline_answer
	config = RunConfig(Path(args.index).resolve(), args.as_of, args.top_k)
	client = deepseek_client()
	return lambda qa_input, record: rag_v1_answer(qa_input, record, config, client)


def candidate_config(args: argparse.Namespace) -> Optional[dict]:
	if args.candidate != "rag_v1":
		return None
	index_dir = Path(args.index).resolve()
	return {
		"index": shown_path(index_dir),
		"index_files": hash_list([index_dir / name for name in INDEX_FILES]),
		"as_of": args.as_of.isoformat(),
		"top_k": args.top_k,
	}


def runner_changes_since_frozen() -> list[dict]:
	"""与 frozen.v2.json 登记的运行器哈希比较；变更原因见 eval/README.md 的运行器变更记录。"""
	frozen = json.loads(FROZEN_V2.read_text(encoding="utf-8"))["fixed_conditions"]["evaluation_runner"]
	current = {item["path"]: item["sha256"] for item in hash_list([COURSE_DIR / path for path in RUNNER_FILES])}
	return [
		{"path": item["path"], "frozen_v2_sha256": item["sha256"], "current_sha256": current[item["path"]]}
		for item in frozen if current.get(item["path"]) != item["sha256"]
	]


def build_manifest(args: argparse.Namespace, dataset_path: Path, total: int, selected: list[GoldenCase],
		corpus_paths: list[str]) -> dict:
	settings = load_settings()
	prompt = CANDIDATE_PROMPTS[args.candidate]
	return {
		"run_id": args.run_id,
		"created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
		"candidate": args.candidate,
		# 只记录模型名和端点，不记录密钥
		"model": settings["LLM_MODEL"],
		"llm_base_url": settings["LLM_BASE_URL"],
		"model_settings": {
			"response_format": {"type": "json_object"},
			"system_prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
			"system_prompt": prompt,
			"other_parameters": "请求中没有设置 temperature、top_p、max_tokens、seed",
		},
		"candidate_config": candidate_config(args),
		"dataset": {**file_hash(dataset_path), "total_cases": total},
		"selected_case_ids": [case["id"] for case in selected],
		"fixed_conditions": hash_list([COURSE_DIR / path for path in corpus_paths + list(FIXED_FILES)]),
		"candidate_code": hash_list([COURSE_DIR / path for path in CANDIDATE_FILES[args.candidate]]),
		"evaluation_runner": hash_list([COURSE_DIR / path for path in RUNNER_FILES]),
		"runner_changes_since_frozen_v2": runner_changes_since_frozen(),
	}


def recorded_hashes(manifest: dict) -> list[dict]:
	groups = ["fixed_conditions", "candidate_code", "evaluation_runner"]
	items = [manifest["dataset"]] + [item for group in groups for item in manifest[group]]
	return items + (manifest["candidate_config"]["index_files"] if manifest["candidate_config"] else [])


def check_hashes_after_run(manifest: dict) -> dict:
	"""跑完后重新计算 manifest 里登记的每个文件；有变化就列出来，说明这次运行的条件不再可信。"""
	changed = [
		item["path"] for item in recorded_hashes(manifest)
		if file_hash(COURSE_DIR / item["path"])["sha256"] != item["sha256"]
	]
	return {"checked_files": len(recorded_hashes(manifest)), "all_unchanged": not changed, "changed": changed}


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="W7 评测：逐题运行候选程序并做五项自动检查")
	parser.add_argument("--candidate", required=True, choices=sorted(CANDIDATE_FILES))
	parser.add_argument("--dataset", required=True, help="JSONL 题库路径")
	parser.add_argument("--case-id", action="append", help="只跑指定题，可重复；省略时跑全部")
	parser.add_argument("--run-id", required=True, help="运行编号，结果写到 runs/<run-id>/")
	parser.add_argument("--index", help="rag_v1：索引目录，例如 artifacts/index.v2")
	parser.add_argument("--as-of", type=date.fromisoformat, help="rag_v1：检索日期 YYYY-MM-DD")
	parser.add_argument("--top-k", type=int, help="rag_v1：每题检索返回的块数")
	return parser.parse_args()


def main() -> None:
	args = parse_args()
	check_candidate_options(args)
	if not re.fullmatch(RUN_ID_PATTERN, args.run_id):
		raise SystemExit(f"run-id 只能包含字母、数字、点、下划线和连字符：{args.run_id!r}")
	run_dir = RUNS_DIR / args.run_id
	if run_dir.exists():
		raise SystemExit(f"运行目录已存在，停止以免覆盖：{run_dir}")
	dataset_path = Path(args.dataset).resolve()
	all_cases = load_dataset(dataset_path)
	selected = select_cases(all_cases, args.case_id)
	corpus = load_corpus()
	# 配置缺失会在建目录前停止
	manifest = build_manifest(args, dataset_path, len(all_cases), selected, sorted(corpus))
	answer_fn = make_answer_fn(args)
	run_dir.mkdir(parents=True)
	save_json(run_dir / "manifest.json", manifest)

	traces = []
	with (run_dir / "traces.jsonl").open("x", encoding="utf-8") as trace_file:
		for case in selected:
			trace = run_case(case, answer_fn, corpus)
			# 每题写完立刻落盘，中途中断也保留已完成的题
			trace_file.write(json.dumps(trace, ensure_ascii=False) + "\n")
			trace_file.flush()
			traces.append(trace)
			print(f"{case['id']}：{'调用错误 ' + trace['error']['type'] if trace['error'] else '已完成'}")

	summary = summarize(args.run_id, traces)
	save_json(run_dir / "summary.json", summary)
	with (run_dir / "report.md").open("x", encoding="utf-8") as report_file:
		report_file.write(render_report(manifest, summary, traces) + "\n")
	hash_check = check_hashes_after_run(manifest)
	save_json(run_dir / "hash_check.json", hash_check)
	print(f"调用错误 {summary['call_errors']} 题；{summary['overall']}")
	changed = ", ".join(hash_check["changed"])
	print(f"运行后哈希核对：{'全部一致' if hash_check['all_unchanged'] else '有变化 ' + changed}")
	print(f"报告：{run_dir / 'report.md'}")


if __name__ == "__main__":
	main()
