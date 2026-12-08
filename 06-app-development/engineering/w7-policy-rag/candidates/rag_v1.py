"""W7 rag_v1 候选：先筛选后向量检索（rag/retrieve.py），再用选中的块作答并绑定引用（rag/answer.py）。

输入只有 question 和 role，不读取 golden 答案。
索引路径、as_of、top_k 是运行配置，实际取值写进 retrieval.json 和 trace.json。
在课程目录运行：
	python3 -m candidates.rag_v1 --question "家属探访需要提前多久预约？" --role family --as-of 2026-12-07 \
		--top-k 3 --run-id rag-answer-demo-001
"""

import argparse
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable, Optional

from candidates.baseline import RUN_ID_PATTERN, RUNS_DIR, BaselineError, call_model
from eval.contract import ROLES, QaInput, QaOutput
from providers.smoke_test import COURSE_DIR, load_settings, save_json
from rag.answer import AnswerError, ModelClient, Recorder, answer_from_retrieval, error_record
from rag.embed import EmbeddingError
from rag.retrieve import RetrievalError, load_index, retrieve

DEFAULT_INDEX: Path = COURSE_DIR / "artifacts" / "index.v2"
DEFAULT_TOP_K: int = 3
RUN_ERRORS: tuple[type[Exception], ...] = (RetrievalError, EmbeddingError, AnswerError)


@dataclass(frozen=True)
class RunConfig:
	index_dir: Path = DEFAULT_INDEX
	# 没指定时取运行当天；实际取值会写进 retrieval.json 和 trace.json
	as_of: date = field(default_factory=date.today)
	top_k: int = DEFAULT_TOP_K


def deepseek_client() -> ModelClient:
	"""沿用 .env 里的 LLM 配置和 baseline 的调用逻辑；调用失败转成 AnswerError("api")。"""
	settings = load_settings()

	def send(request: dict) -> dict:
		try:
			return call_model(settings, request).model_dump()
		except BaselineError as error:
			raise AnswerError("api", str(error)) from error

	return ModelClient(settings["LLM_MODEL"], send)


def with_error_record(record: Recorder, step: Callable[[], QaOutput]) -> QaOutput:
	"""执行 step；检索、模型调用、格式或引用出错时先写 error.json 再抛出，已经写下的记录保留。"""
	try:
		return step()
	except RUN_ERRORS as error:
		record("error", error_record(error))
		raise


def answer_question(qa_input: QaInput, record: Optional[Recorder] = None, config: Optional[RunConfig] = None,
		client: Optional[ModelClient] = None) -> QaOutput:
	"""rag_v1 问答：只用 question 和 role。record(name, content) 保存中间记录，可省略。"""
	if qa_input.role not in ROLES:
		raise ValueError(f"未知角色：{qa_input.role!r}")
	save = record or (lambda name, content: None)
	run_config = config or RunConfig()
	model_client = client or deepseek_client()

	def step() -> QaOutput:
		index = load_index(run_config.index_dir)
		retrieval = retrieve(index, qa_input.question, qa_input.role, run_config.as_of, run_config.top_k)
		save("retrieval", retrieval)
		return answer_from_retrieval(qa_input.question, retrieval, model_client, save)

	return with_error_record(save, step)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="W7 rag_v1：检索后作答并绑定引用（单题）")
	parser.add_argument("--question", required=True)
	parser.add_argument("--role", required=True, choices=ROLES, help="由应用传入的认证角色")
	parser.add_argument("--as-of", required=True, type=date.fromisoformat, help="检索日期 YYYY-MM-DD")
	parser.add_argument("--top-k", required=True, type=int)
	parser.add_argument("--index", default=str(DEFAULT_INDEX), help="索引目录，默认 artifacts/index.v2")
	parser.add_argument("--run-id", required=True, help="运行编号，结果写到 runs/<run-id>/")
	return parser.parse_args()


def print_summary(output: QaOutput, run_dir: Path) -> None:
	print(json.dumps(asdict(output), ensure_ascii=False, indent=2))
	trace = json.loads((run_dir / "trace.json").read_text(encoding="utf-8"))
	print(f"模型调用：{trace['model_call']}")
	for item in trace["citations"]:
		print(f"  {item['evidence_id']} → {item['chunk_id']}（{item['section_title']}）"
			f" {item['path']}[{item['quote_start_char']}:{item['quote_end_char']}]：{item['quote']}")
	print(f"记录：{run_dir}")


def main() -> None:
	args = parse_args()
	if not re.fullmatch(RUN_ID_PATTERN, args.run_id):
		raise SystemExit(f"run-id 只能包含字母、数字、点、下划线和连字符：{args.run_id!r}")
	run_dir = RUNS_DIR / args.run_id
	if run_dir.exists():
		raise SystemExit(f"运行目录已存在，停止以免覆盖：{run_dir}")
	client = deepseek_client()  # 配置缺失时在创建运行目录之前就停止
	run_dir.mkdir(parents=True)

	def record(name: str, content: dict) -> None:
		save_json(run_dir / f"{name}.json", content)

	config = RunConfig(Path(args.index), args.as_of, args.top_k)
	try:
		output = answer_question(QaInput(question=args.question, role=args.role), record, config, client)
	except RUN_ERRORS as error:
		raise SystemExit(f"rag_v1 失败：{error}（记录见 {run_dir}）") from error
	record("qa_output", asdict(output))
	print_summary(output, run_dir)


if __name__ == "__main__":
	main()
