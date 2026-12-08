"""W7 Policy RAG 问答程序的输入输出契约。

问答程序只能拿到 QaInput（question + role）。golden case 里的 expected_answer、
expected_sources 只给检查器和人工评分用，不能传给问答程序。
"""

from dataclasses import dataclass, fields
from typing import Optional, TypedDict

ROLES: tuple[str, ...] = ("family", "staff")


class ExpectedSource(TypedDict):
	path: str
	document_id: str
	version: str
	quote: str


class GoldenCase(TypedDict):
	"""golden.v1.jsonl 的一行；expected_* 只给检查器和人工评分用。"""

	id: str
	category: str
	question: str
	role: str
	expected_behavior: str
	expected_answer: str
	expected_sources: list[ExpectedSource]


@dataclass(frozen=True)
class QaInput:
	question: str
	# 由应用按登录身份传入；不能从问题文字推断（例如"我是员工"不改变 role）
	role: str


@dataclass(frozen=True)
class Source:
	"""回答引用的来源；字段与 golden.v1.jsonl 的 expected_sources 相同。"""

	path: str
	document_id: str
	version: str
	quote: str


@dataclass(frozen=True)
class RetrievedContext:
	"""实际交给模型的一份资料；text 是实际提供的原文。"""

	path: str
	document_id: str
	version: str
	text: str


@dataclass(frozen=True)
class QaOutput:
	answer: str
	no_answer: bool
	sources: list[Source]
	# None = 没有记录实际资料（检索、权限检查记为未验证）；[] = 记录了，但没给模型任何资料
	retrieved_contexts: Optional[list[RetrievedContext]]


SOURCE_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(Source))
CONTEXT_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(RetrievedContext))


def input_from_case(case: GoldenCase) -> QaInput:
	# 只取 question 和 role：期望答案和期望来源不能泄露给问答程序
	role = case["role"]
	if role not in ROLES:
		raise ValueError(f"未知角色：{role!r}，允许的角色：{', '.join(ROLES)}")
	return QaInput(question=case["question"], role=role)


def output_from_dict(raw: dict[str, object]) -> QaOutput:
	"""把已通过格式检查的原始输出转成 QaOutput；多余字段忽略。"""
	contexts = raw["retrieved_contexts"]
	return QaOutput(
		answer=raw["answer"],
		no_answer=raw["no_answer"],
		sources=[Source(**{name: item[name] for name in SOURCE_FIELDS}) for item in raw["sources"]],
		retrieved_contexts=None if contexts is None else [
			RetrievedContext(**{name: item[name] for name in CONTEXT_FIELDS}) for item in contexts
		],
	)
