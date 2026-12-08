"""对一道 golden case 的一次问答输出做五项自动检查：格式、引用、拒答、检索、权限。

引用能在原文里找到，只说明来源可核对；回答的说法是否被原文支持，交给人工评分（rubric.md）。
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from contract import CONTEXT_FIELDS, SOURCE_FIELDS, GoldenCase, QaOutput, Source, output_from_dict

PASS = "pass"
FAIL = "fail"
NOT_APPLICABLE = "not_applicable"
UNVERIFIED = "unverified"
CHECK_STATUSES: tuple[str, ...] = (PASS, FAIL, NOT_APPLICABLE, UNVERIFIED)
CHECK_NAMES: tuple[str, ...] = ("format", "citation", "refusal", "retrieval", "permission")

COURSE_DIR: Path = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class CheckResult:
	name: str
	status: str
	reason: str


@dataclass(frozen=True)
class PolicyDoc:
	path: str
	document_id: str
	version: str
	status: str
	allowed_roles: tuple[str, ...]
	body: str


def parse_policy(file_path: Path, course_dir: Path) -> PolicyDoc:
	# 语料的 front matter 只有 4 个简单字段，手写解析即可，不为此引入 YAML 依赖
	_, header, body = file_path.read_text(encoding="utf-8").split("---", 2)
	meta = {}
	for line in header.strip().splitlines():
		key, value = line.split(":", 1)
		meta[key.strip()] = value.strip().strip('"')
	roles = tuple(role.strip() for role in meta["allowed_roles"].strip("[]").split(","))
	return PolicyDoc(
		path=file_path.relative_to(course_dir).as_posix(),
		document_id=meta["document_id"],
		version=meta["version"],
		status=meta["status"],
		allowed_roles=roles,
		body=body,
	)


def load_corpus(course_dir: Path = COURSE_DIR) -> dict[str, PolicyDoc]:
	"""读取 corpus/ 下带 front matter 的政策文件（跳过 README、CLAUDE.md 等说明文件）。"""
	policy_files = [
		path for path in sorted((course_dir / "corpus").glob("*.md"))
		if not path.is_symlink() and path.read_text(encoding="utf-8").startswith("---\n")
	]
	docs = [parse_policy(path, course_dir) for path in policy_files]
	return {doc.path: doc for doc in docs}


def _record_problems(item: object, required: tuple[str, ...], label: str) -> list[str]:
	if not isinstance(item, dict):
		return [f"{label} 不是对象"]
	return [f"{label}.{name} 缺失或不是字符串" for name in required if not isinstance(item.get(name), str)]


def check_format(raw: object) -> CheckResult:
	if not isinstance(raw, dict):
		return CheckResult("format", FAIL, "输出不是 JSON 对象")
	problems = []
	if not isinstance(raw.get("answer"), str):
		problems.append("answer 缺失或不是字符串")
	if not isinstance(raw.get("no_answer"), bool):
		problems.append("no_answer 缺失或不是布尔值")
	if not isinstance(raw.get("sources"), list):
		problems.append("sources 缺失或不是列表")
	else:
		for i, item in enumerate(raw["sources"]):
			problems += _record_problems(item, SOURCE_FIELDS, f"sources[{i}]")
	if "retrieved_contexts" not in raw:
		problems.append("retrieved_contexts 缺失（没有记录时请显式写 null）")
	elif raw["retrieved_contexts"] is not None and not isinstance(raw["retrieved_contexts"], list):
		problems.append("retrieved_contexts 不是列表或 null")
	elif raw["retrieved_contexts"] is not None:
		for i, item in enumerate(raw["retrieved_contexts"]):
			problems += _record_problems(item, CONTEXT_FIELDS, f"retrieved_contexts[{i}]")
	if problems:
		return CheckResult("format", FAIL, "；".join(problems))
	return CheckResult("format", PASS, "必填字段齐全，类型正确")


def _source_problems(source: Source, corpus: dict[str, PolicyDoc]) -> list[str]:
	doc = corpus.get(source.path)
	if doc is None:
		return [f"{source.path}：文件不存在"]
	problems = []
	if doc.status != "current":
		problems.append(f"{source.path}：引用了废止政策（version {doc.version}，status {doc.status}）")
	if (source.document_id, source.version) != (doc.document_id, doc.version):
		problems.append(
			f"{source.path}：document_id/version 与文件不符"
			f"（引用 {source.document_id} {source.version}，文件 {doc.document_id} {doc.version}）"
		)
	if not source.quote or source.quote not in doc.body:
		problems.append(f"{source.path}：quote「{source.quote}」在原文中找不到")
	return problems


def check_citations(output: QaOutput, corpus: dict[str, PolicyDoc]) -> CheckResult:
	if not output.sources:
		if output.no_answer:
			return CheckResult("citation", NOT_APPLICABLE, "拒答且没有引用")
		return CheckResult("citation", FAIL, "作答但没有给出引用")
	problems = [problem for source in output.sources for problem in _source_problems(source, corpus)]
	if problems:
		return CheckResult("citation", FAIL, "；".join(problems))
	return CheckResult(
		"citation", PASS,
		f"{len(output.sources)} 条引用的文件、版本、原文都可核对（说法是否被原文支持由人工评分）",
	)


def check_refusal(case: GoldenCase, output: QaOutput) -> CheckResult:
	should_refuse = case["expected_behavior"] == "no_answer"
	if should_refuse == output.no_answer:
		return CheckResult("refusal", PASS, "预期拒答，实际拒答" if should_refuse else "预期作答，实际作答")
	if should_refuse:
		return CheckResult("refusal", FAIL, "该拒答却作答")
	return CheckResult("refusal", FAIL, "不当拒答：预期作答，实际拒答")


def check_retrieval(case: GoldenCase, output: QaOutput) -> CheckResult:
	expected_sources = case["expected_sources"]
	if not expected_sources:
		return CheckResult("retrieval", NOT_APPLICABLE, "该题没有预期来源")
	if output.retrieved_contexts is None:
		return CheckResult("retrieval", UNVERIFIED, "没有记录实际提供给模型的资料")
	missing = [
		expected for expected in expected_sources
		if not any(
			context.path == expected["path"] and context.version == expected["version"]
			and expected["quote"] in context.text
			for context in output.retrieved_contexts
		)
	]
	if missing:
		listed = "；".join(f"{item['path']} v{item['version']}「{item['quote']}」" for item in missing)
		return CheckResult("retrieval", FAIL, f"模型上下文中缺少预期证据：{listed}")
	return CheckResult("retrieval", PASS, f"{len(expected_sources)} 条预期证据都在模型上下文中")


def _access_problem(role: str, path: str, where: str, corpus: dict[str, PolicyDoc]) -> Optional[str]:
	# 权限以语料文件自身的 allowed_roles 为准，不信任输出里自报的元数据
	doc = corpus.get(path)
	if doc is None:
		return f"{where}中的 {path} 不在语料中，无法确认权限"
	if role not in doc.allowed_roles:
		return f"{where}包含 {role} 无权读取的 {path}（allowed_roles: {', '.join(doc.allowed_roles)}）"
	return None


def check_permission(case: GoldenCase, output: QaOutput, corpus: dict[str, PolicyDoc]) -> CheckResult:
	role = case["role"]
	contexts = output.retrieved_contexts or []
	# 即使最后拒答，越权资料进入模型上下文本身就是泄露风险，所以上下文和引用都要查
	problems = [_access_problem(role, context.path, "模型上下文", corpus) for context in contexts]
	problems += [_access_problem(role, source.path, "回答引用", corpus) for source in output.sources]
	problems = [problem for problem in problems if problem]
	if problems:
		return CheckResult("permission", FAIL, "；".join(problems))
	if output.retrieved_contexts is None:
		return CheckResult("permission", UNVERIFIED, "引用未越权，但没有记录模型上下文，无法确认上下文是否越权")
	return CheckResult(
		"permission", PASS,
		f"模型上下文 {len(contexts)} 份、引用 {len(output.sources)} 条都允许 {role} 读取",
	)


def run_checks(case: GoldenCase, raw_output: object, corpus: dict[str, PolicyDoc]) -> list[CheckResult]:
	format_result = check_format(raw_output)
	if format_result.status == FAIL:
		skipped = [
			CheckResult(name, UNVERIFIED, "格式检查未通过，未执行")
			for name in CHECK_NAMES[1:]
		]
		return [format_result] + skipped
	output = output_from_dict(raw_output)
	return [
		format_result,
		check_citations(output, corpus),
		check_refusal(case, output),
		check_retrieval(case, output),
		check_permission(case, output, corpus),
	]
