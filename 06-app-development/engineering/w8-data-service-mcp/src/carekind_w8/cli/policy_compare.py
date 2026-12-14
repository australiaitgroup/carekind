"""W8 第 07 步：真实检索对照。同一组 question、role、as_of、top_k，先直接调用 W7 原始 Python 入口，再经 W8 连接模块调用。

W7 原始入口 = W7 自己的 load_index() + retrieve()，embedder 不传：W7 每次调用都按自己的默认方式重新加载一份模型（与连接模块的实例无关）。
W8 连接模块 = W7PolicySearch（另一份模型实例，自己的索引副本）。两边都在离线模式下只用本机缓存的模型。
比较：片段顺序、排名、分数（容差 SCORE_TOLERANCE）、正文、出处字段、生效日期。只比较检索片段，不生成回答。
"""

import platform
import time
from dataclasses import asdict
from importlib.metadata import version as package_version

from carekind_w8.adapters.w7_loader import W7Modules
from carekind_w8.adapters.w7_policy import W7PolicySearch
from carekind_w8.domain.models import PolicyHit, PolicySearchResult, SearchPolicyInput

# 两边是同一个模型、同一台机器、同一份向量：分数理应几乎完全相同；1e-6 只容忍浮点运算顺序带来的微小差别
SCORE_TOLERANCE: float = 1e-6
LIBRARIES: tuple[str, ...] = ("sentence-transformers", "transformers", "torch")


def w7_view(match: dict) -> dict:
	return {
		"rank": match["rank"], "chunk_id": match["chunk_id"], "score": match["score"], "text": match["text"],
		"path": match["path"], "document_id": match["document_id"], "version": match["version"],
		"section_id": match["section_id"], "section_title": match["section_title"],
		"start_char": match["start_char"], "end_char": match["end_char"], "effective_date": match["effective_date"],
	}


def w8_view(hit: PolicyHit) -> dict:
	source = hit.source
	return {
		"rank": hit.rank, "chunk_id": source.chunk_id, "score": hit.relevance_score, "text": hit.text,
		"path": source.path, "document_id": source.document_id, "version": source.document_version,
		"section_id": source.section_id, "section_title": source.section_title,
		"start_char": source.start_char, "end_char": source.end_char,
		"effective_date": None if hit.effective_date is None else hit.effective_date.isoformat(),
	}


def differences(w7_rows: list[dict], w8_rows: list[dict]) -> list[str]:
	"""逐个字段比较；分数按容差比较，其余字段必须完全相同。返回差异说明，空列表表示一致。"""
	if [row["chunk_id"] for row in w7_rows] != [row["chunk_id"] for row in w8_rows]:
		return ["片段或顺序不同"]
	found = []
	for w7_row, w8_row in zip(w7_rows, w8_rows):
		for field, w7_value in w7_row.items():
			w8_value = w8_row[field]
			if field == "score":
				if abs(w7_value - w8_value) > SCORE_TOLERANCE:
					found.append(f"#{w7_row['rank']} 分数差 {abs(w7_value - w8_value):.2e}")
			elif w7_value != w8_value:
				found.append(f"#{w7_row['rank']} 字段 {field} 不同")
	return found


def run_w7_direct(modules: W7Modules, query: SearchPolicyInput, policy_role: str, index: object) -> tuple[dict, float]:
	started = time.perf_counter()
	raw = modules.retrieve_module.retrieve(index, query.question, policy_role, query.as_of, query.top_k)
	return raw, time.perf_counter() - started


def compare_role(
	modules: W7Modules, index: object, bridge: W7PolicySearch, query: SearchPolicyInput, policy_role: str,
) -> dict:
	raw, w7_seconds = run_w7_direct(modules, query, policy_role, index)
	started = time.perf_counter()
	result: PolicySearchResult = bridge.search(query, policy_role)
	bridge_seconds = time.perf_counter() - started
	w7_rows = [w7_view(match) for match in raw["matches"]]
	w8_rows = [w8_view(hit) for hit in result.hits]
	found = differences(w7_rows, w8_rows)
	if raw["index"] != {"path": result.index.index_path, "manifest_sha256": result.index.manifest_sha256,
			"model_id": result.index.model_id, "model_revision": result.index.model_revision}:
		found.append("两边报告的索引或模型标识不同")
	return {
		"policy_role": policy_role,
		"index": raw["index"],
		"verdict": "一致" if not found else "不一致",
		"differences": found,
		"max_score_difference": max((abs(a["score"] - b["score"]) for a, b in zip(w7_rows, w8_rows)), default=0.0),
		"w7_direct": {"seconds_total_with_fresh_model_load": round(w7_seconds, 4), "timings_seconds": raw["timings_seconds"],
			"matches": w7_rows, "unverified_count_all_candidates": len(raw["unverified"])},
		"w8_bridge": {"seconds": round(bridge_seconds, 4), "hits": w8_rows, "unverified": list(result.unverified),
			"no_match_reason": result.no_match_reason, "stats_after": asdict(bridge.stats)},
	}


def run_comparison(modules: W7Modules, query: SearchPolicyInput, roles: tuple[str, ...]) -> dict:
	"""两个角色各比较一次。W7 直接调用自己读一次索引；连接模块另读一次（两边互不共享对象）。"""
	retrieve_module = modules.retrieve_module
	index = retrieve_module.load_index(modules.default_index_dir, modules.default_config_path)
	bridge = W7PolicySearch(modules.w7_dir)
	comparisons = [compare_role(modules, index, bridge, query, role) for role in roles]
	return {
		"kind": "实际检索对照（本机缓存的真实向量模型，离线模式）",
		"parameters": {"question": query.question, "as_of": query.as_of.isoformat(), "top_k": query.top_k,
			"roles": list(roles), "score_tolerance": SCORE_TOLERANCE},
		"index": comparisons[0]["index"],
		"environment": {"python": platform.python_version(), "platform": platform.platform(),
			"libraries": {name: package_version(name) for name in LIBRARIES}},
		"comparisons": comparisons,
		"all_consistent": all(item["verdict"] == "一致" for item in comparisons),
	}
