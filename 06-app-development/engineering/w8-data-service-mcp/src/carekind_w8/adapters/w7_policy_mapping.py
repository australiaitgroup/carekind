"""W8 第 07 步：把 W7 retrieve() 返回的 dict 转成 W8 约定的 PolicySearchResult。只做格式转换和形状核对。

W7 的结果里有课程用的内部诊断：filtering（每一块为什么被保留或排除）、counts（筛选前后各几块）、timings，
以及 unverified（所有候选块里没写 effective_date 的块，包括没有返回的块）。对外结果只保留：
- 返回片段本身：排名、分数、正文、出处（文档、版本、章节、chunk_id、原文路径、字符范围）、生效日期状态；
- 只针对返回片段的"未验证"说明（没返回的块编号不能出现，否则等于告诉调用方"还有哪些块存在"）；
- 索引和模型标识；空结果的原因。
两句说明用 ports/records.py 的统一写法（和内存 fake 相同）；W7 的 unverified 只用来核对"返回的未验证片段，W7 也认为未验证"。
W7 的输出不符合约定（字段缺失、排名不连续、回显不一致）时抛 DataAccessError，不悄悄修补。
"""

from datetime import date

from carekind_w8.domain.models import PolicyHit, PolicyIndexRef, PolicySearchResult, PolicySourceRef, SearchPolicyInput
from carekind_w8.ports.records import DataAccessError, no_match_reason, unverified_effective_date_notes

CONVERT_OPERATION: str = "转换 W7 检索结果"


def contract_error(reason: str) -> DataAccessError:
	return DataAccessError(CONVERT_OPERATION, f"W7 返回结果不符合约定：{reason}")


def to_policy_hit(match: dict) -> PolicyHit:
	"""一条 W7 match → PolicyHit。effective_date 为 null 时保持"未验证"，不推断日期。"""
	effective_text = match["effective_date"]
	effective_date = None if effective_text is None else date.fromisoformat(effective_text)
	source = PolicySourceRef(
		document_id=match["document_id"],
		document_version=match["version"],
		section_id=match["section_id"],
		section_title=match["section_title"],
		chunk_id=match["chunk_id"],
		path=match["path"],
		start_char=match["start_char"],
		end_char=match["end_char"],
	)
	return PolicyHit(
		rank=match["rank"],
		relevance_score=float(match["score"]),
		text=match["text"],
		source=source,
		effective_date=effective_date,
		effective_date_verified=effective_date is not None,
	)


def check_echo(raw: dict, query: SearchPolicyInput, policy_role: str) -> None:
	echoed = (raw["role"], raw["as_of"], raw["top_k"], raw["question"])
	expected = (policy_role, query.as_of.isoformat(), query.top_k, query.question)
	if echoed != expected:
		raise contract_error("角色、日期、top_k 或问题的回显与请求不一致")


def check_matches(matches: list[dict], policy_role: str, top_k: int) -> None:
	if len(matches) > top_k:
		raise contract_error("返回片段多于 top_k")
	if [match["rank"] for match in matches] != list(range(1, len(matches) + 1)):
		raise contract_error("rank 不是从 1 开始连续递增")
	# 只核对 W7 已经做完的筛选结果，不重新筛选：发现不符就报错，而不是悄悄删掉片段
	for match in matches:
		if policy_role not in match["allowed_roles"] or match["status"] != "current":
			raise contract_error(f"{match['chunk_id']} 不该出现在角色 {policy_role} 的结果里")


def check_unverified_notes(raw_notes: list[str], hits: tuple[PolicyHit, ...]) -> None:
	"""W7 的 unverified 覆盖全部候选块（包括没有返回的）。这里只核对：每个未验证的返回片段，W7 也给了说明。
	对外的说明不照抄 W7 的列表，而是只为返回片段重新生成（见 to_policy_search_result）。"""
	noted_ids = {note.split("：", 1)[0] for note in raw_notes}
	for hit in hits:
		if not hit.effective_date_verified and hit.source.chunk_id not in noted_ids:
			raise contract_error(f"{hit.source.chunk_id} 没有生效日期，但 W7 没有给出未验证说明")


def to_index_ref(raw_index: dict) -> PolicyIndexRef:
	return PolicyIndexRef(
		index_path=raw_index["path"],
		manifest_sha256=raw_index["manifest_sha256"],
		model_id=raw_index["model_id"],
		model_revision=raw_index["model_revision"],
	)


def to_policy_search_result(raw: dict, query: SearchPolicyInput, policy_role: str) -> PolicySearchResult:
	"""W7 retrieve() 的完整结果 → PolicySearchResult。不带 filtering、counts、timings 和未返回块的编号。"""
	try:
		check_echo(raw, query, policy_role)
		check_matches(raw["matches"], policy_role, query.top_k)
		hits = tuple(to_policy_hit(match) for match in raw["matches"])
		index = to_index_ref(raw["index"])
		raw_notes = list(raw["unverified"])
		empty_reason = raw["empty_reason"]
	except (KeyError, TypeError, ValueError) as error:
		raise contract_error(f"字段缺失或类型不对（{type(error).__name__}）") from error
	if not hits and not empty_reason:
		raise contract_error("没有返回片段，也没有说明原因")
	check_unverified_notes(raw_notes, hits)
	return PolicySearchResult(
		policy_role=policy_role,
		as_of=query.as_of,
		top_k=query.top_k,
		hits=hits,
		index=index,
		no_match_reason=None if hits else no_match_reason(policy_role, query.as_of),
		unverified=unverified_effective_date_notes(hits, query.as_of),
	)
