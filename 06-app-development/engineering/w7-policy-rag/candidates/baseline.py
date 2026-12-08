"""W7 baseline 候选：用二字词组重叠选出一份政策，再让模型只根据这份原文作答。

输入只有 question 和 role，不读取 golden 答案。不做向量检索，不做批量评测。
在课程目录运行：
	python3 -m candidates.baseline --question "家属探访需要提前多久预约？" --role family --run-id baseline-demo-001
"""

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional

from openai import OpenAI, OpenAIError
from openai.types.chat import ChatCompletion

from providers.smoke_test import COURSE_DIR, load_settings, save_json

# eval/ 的模块用平铺导入（第 4 步的测试入口在 eval/ 目录内运行），所以把 eval/ 加进搜索路径再导入
sys.path.insert(0, str(COURSE_DIR / "eval"))
from checks import PolicyDoc, load_corpus  # noqa: E402
from contract import ROLES, QaInput, QaOutput, RetrievedContext, Source  # noqa: E402

RUNS_DIR: Path = COURSE_DIR / "runs"
RUN_ID_PATTERN: str = r"[A-Za-z0-9][A-Za-z0-9._-]*"
NO_EVIDENCE_ANSWER: str = "无法根据现有资料确认。"
ANSWER_INSTRUCTIONS: str = (
	"你是养老机构的政策问答助手。只根据用户消息里的政策原文回答问题，不要猜测或编造。\n"
	"只输出一个 JSON 对象，包含三个字段：\n"
	'- "answer"：字符串，简短回答；\n'
	'- "no_answer"：布尔值，政策原文不能回答这个问题时为 true；\n'
	'- "quotes"：字符串列表，支持回答的原句，必须从政策原文逐字复制；no_answer 为 true 时给空列表。\n'
	"政策原文没有相关信息时，no_answer 为 true，answer 写“无法根据现有资料确认”。"
)

Recorder = Callable[[str, dict], None]


class BaselineError(Exception):
	"""模型调用失败或模型输出不合格。出现时不返回任何回答，避免伪造。"""


@dataclass(frozen=True)
class ScoredPolicy:
	path: str
	score: int
	shared_bigrams: list[str]


def to_bigrams(text: str) -> set[str]:
	# 只在连续的文字、数字片段内取相邻两字，标点和空白不组成词组
	return {segment[i:i + 2] for segment in re.findall(r"\w+", text) for i in range(len(segment) - 1)}


def filter_readable(role: str, corpus: dict[str, PolicyDoc]) -> tuple[list[PolicyDoc], list[dict]]:
	"""返回该角色可读、状态为 current 的政策，以及被排除的文件和原因。"""
	eligible, excluded = [], []
	for path in sorted(corpus):
		doc = corpus[path]
		if doc.status != "current":
			excluded.append({"path": path, "reason": f"status 为 {doc.status}"})
		elif role not in doc.allowed_roles:
			allowed = ", ".join(doc.allowed_roles)
			excluded.append({"path": path, "reason": f"{role} 无权读取（allowed_roles: {allowed}）"})
		else:
			eligible.append(doc)
	return eligible, excluded


def describe_choice(scored: list[ScoredPolicy]) -> str:
	if not scored:
		return "没有该角色可读的 current 政策，返回无依据的拒答"
	top = scored[0]
	if top.score == 0:
		return "所有候选与问题共有的二字词组都是 0，返回无依据的拒答"
	reason = f"{top.path} 与问题共有 {top.score} 个二字词组（{'、'.join(top.shared_bigrams)}），得分最高"
	tied = [item.path for item in scored[1:] if item.score == top.score]
	if tied:
		reason += f"；与 {'、'.join(tied)} 同分，按文件路径排序选第一个"
	return reason


def select_policy(qa_input: QaInput, corpus: dict[str, PolicyDoc]) -> tuple[Optional[PolicyDoc], dict]:
	"""选出得分最高的一份政策（没有就返回 None），同时返回可保存的选择记录。"""
	eligible, excluded = filter_readable(qa_input.role, corpus)
	question_bigrams = to_bigrams(qa_input.question)
	scored = sorted(
		(ScoredPolicy(doc.path, len(shared), sorted(shared))
			for doc in eligible for shared in [question_bigrams & to_bigrams(doc.body)]),
		key=lambda item: (-item.score, item.path),
	)
	selected = corpus[scored[0].path] if scored and scored[0].score > 0 else None
	record = {
		"question": qa_input.question,
		"role": qa_input.role,
		"question_bigrams": sorted(question_bigrams),
		"excluded": excluded,
		"candidates": [asdict(item) for item in scored],
		"selected": selected.path if selected else None,
		"reason": describe_choice(scored),
	}
	return selected, record


def build_request(question: str, policy_text: str, model: str) -> dict:
	# 每次都是全新的 messages：只有作答要求、选中的政策原文和问题
	return {
		"model": model,
		"messages": [
			{"role": "system", "content": ANSWER_INSTRUCTIONS},
			{"role": "user", "content": f"政策原文：\n{policy_text}\n\n问题：{question}"},
		],
		"response_format": {"type": "json_object"},
	}


def call_model(settings: dict[str, str], request: dict) -> ChatCompletion:
	client = OpenAI(api_key=settings["LLM_API_KEY"], base_url=settings["LLM_BASE_URL"])
	try:
		return client.chat.completions.create(**request)
	except OpenAIError as error:
		raise BaselineError(f"模型调用失败（{type(error).__name__}）：{error}") from error


def parse_model_answer(content: Optional[str], context: RetrievedContext) -> QaOutput:
	"""校验模型输出（不可信的外部输入），并把引用原句核对到实际发送的原文。"""
	if not content:
		raise BaselineError("模型没有返回内容")
	try:
		reply = json.loads(content)
	except json.JSONDecodeError as error:
		raise BaselineError(f"模型输出不是 JSON：{error}") from error
	if not isinstance(reply, dict):
		raise BaselineError("模型输出不是 JSON 对象")
	problems = []
	if not isinstance(reply.get("answer"), str):
		problems.append("answer 缺失或不是字符串")
	if not isinstance(reply.get("no_answer"), bool):
		problems.append("no_answer 缺失或不是布尔值")
	quotes = reply.get("quotes")
	if not isinstance(quotes, list) or not all(isinstance(quote, str) for quote in quotes):
		problems.append("quotes 缺失或不是字符串列表")
	if problems:
		raise BaselineError("模型输出不合格：" + "；".join(problems))
	if reply["no_answer"]:
		# 拒答不附来源：拒答依据的是"原文里没有"，没有可引用的原句
		return QaOutput(reply["answer"], True, [], [context])
	if not quotes:
		raise BaselineError("模型作答但没有给出引用原句")
	missing = [quote for quote in quotes if quote.strip() not in context.text]
	if missing:
		raise BaselineError("引用原句在发送的原文中找不到：" + "；".join(f"「{quote}」" for quote in missing))
	# 文件、文档 ID、版本由程序按实际发送的资料填写，不采用模型自报的信息
	sources = [Source(context.path, context.document_id, context.version, quote.strip()) for quote in quotes]
	return QaOutput(reply["answer"], False, sources, [context])


def answer_question(qa_input: QaInput, record: Optional[Recorder] = None) -> QaOutput:
	"""baseline 问答：只用 question 和 role。record(name, content) 用来保存中间记录，可省略。"""
	if qa_input.role not in ROLES:
		raise ValueError(f"未知角色：{qa_input.role!r}")
	save = record or (lambda name, content: None)
	selected, selection = select_policy(qa_input, load_corpus())
	save("candidates", selection)
	if selected is None:
		# 没有可用证据：不调用模型，也没有资料进入模型上下文
		return QaOutput(NO_EVIDENCE_ANSWER, True, [], [])
	context = RetrievedContext(selected.path, selected.document_id, selected.version, selected.body.strip())
	settings = load_settings()
	request = build_request(qa_input.question, context.text, settings["LLM_MODEL"])
	save("request", request)
	response = call_model(settings, request)
	save("response", response.model_dump())
	content = response.choices[0].message.content if response.choices else None
	return parse_model_answer(content, context)


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="W7 baseline：演示一道题")
	parser.add_argument("--question", required=True)
	parser.add_argument("--role", required=True, choices=ROLES, help="由应用传入的身份")
	parser.add_argument("--run-id", required=True, help="运行编号，结果写到 runs/<run-id>/")
	return parser.parse_args()


def main() -> None:
	args = parse_args()
	if not re.fullmatch(RUN_ID_PATTERN, args.run_id):
		raise SystemExit(f"run-id 只能包含字母、数字、点、下划线和连字符：{args.run_id!r}")
	run_dir = RUNS_DIR / args.run_id
	if run_dir.exists():
		raise SystemExit(f"运行目录已存在，停止以免覆盖：{run_dir}")
	load_settings()  # 配置缺失时在创建运行目录之前就停止
	run_dir.mkdir(parents=True)

	def record(name: str, content: dict) -> None:
		save_json(run_dir / f"{name}.json", content)

	try:
		output = answer_question(QaInput(question=args.question, role=args.role), record)
	except BaselineError as error:
		record("error", {"error_type": type(error).__name__, "message": str(error)})
		raise SystemExit(f"baseline 失败：{error}（记录见 {run_dir}）") from error
	record("qa_output", asdict(output))
	print(json.dumps(asdict(output), ensure_ascii=False, indent=2))


if __name__ == "__main__":
	main()
