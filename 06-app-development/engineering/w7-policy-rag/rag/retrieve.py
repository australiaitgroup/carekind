"""第 12 步：先按角色、状态和生效日期筛选，再对合格的块做向量检索。

role 由调用程序按认证身份传入；问题文字里的身份声明或"忽略权限"不改变它，筛选也不读问题。
相似度排序只表示相关，不代表这些块能回答问题；本阶段不设分数门槛。不生成回答。
在课程目录运行：
	python3 -m rag.retrieve --index artifacts/index.v2 --question "..." --role family --as-of 2026-12-07 \
		--top-k 3 --out runs/retrieval-demo-001/retrieval.json
"""

import argparse
import hashlib
import json
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Optional

from eval.contract import ROLES
from rag.build_index import IndexBuildError, display_path, read_chunks, verify_index
from rag.embed import DEFAULT_EMBEDDING_CONFIG, Embedder, EmbeddingConfig, EmbeddingError, load_embedding_config

CURRENT_STATUS: str = "current"
RELEVANCE_NOTE: str = "分数只表示问题与块的语义相关程度，不代表这些块能回答问题；本阶段不设分数门槛"
# 与索引必须一致的编码参数：任何一项不同，问题向量和文档向量就不在同一个空间里比较
ENCODING_KEYS: tuple[str, ...] = (
	"document_prompt", "query_prompt", "normalize_embeddings", "normalization", "similarity", "truncation",
)


class RetrievalError(Exception):
	"""索引不可信、配置不一致或参数不合法。出现时不返回检索结果。"""


@dataclass(frozen=True)
class LoadedIndex:
	path: Path
	config: EmbeddingConfig
	manifest: dict
	chunks: list[dict]
	vectors: dict[str, list[float]]


def check_index_matches_config(manifest: dict, config_path: Path, config: EmbeddingConfig) -> None:
	raw_config = json.loads(config_path.read_text(encoding="utf-8"))
	model = manifest["model"]
	problems = [
		f"{name}：索引 {model[name]!r}，配置 {value!r}"
		for name, value in (("model_id", config.model_id), ("model_revision", config.model_revision),
			("resolved_revision", config.model_revision), ("dimension", config.expected_dimension),
			("max_seq_length", config.max_seq_length))
		if model[name] != value
	]
	problems += [
		f"encoding.{name}：索引 {manifest['encoding'][name]!r}，配置 {raw_config[name]!r}"
		for name in ENCODING_KEYS if manifest["encoding"][name] != raw_config[name]
	]
	if problems:
		raise RetrievalError("索引与当前向量化配置不一致：\n" + "\n".join(f"  - {problem}" for problem in problems))


def load_index(index_dir: Path, config_path: Path = DEFAULT_EMBEDDING_CONFIG) -> LoadedIndex:
	"""读取索引并核对：输出哈希、chunk_id 对应、向量维度和归一化（复用建索引时的 verify_index），以及模型和编码参数。"""
	manifest_path = index_dir / "manifest.json"
	if not manifest_path.is_file():
		raise RetrievalError(f"找不到索引清单：{manifest_path}")
	manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
	config = load_embedding_config(config_path)
	check_index_matches_config(manifest, config_path, config)
	chunks = read_chunks(index_dir / "chunks.jsonl")
	try:
		verify_index(index_dir, chunks, config.expected_dimension, config.normalize_embeddings)
	except IndexBuildError as error:
		raise RetrievalError(f"索引校验没通过：{error}") from error
	vectors = {
		row["chunk_id"]: row["vector"]
		for row in map(json.loads, (index_dir / "vectors.jsonl").read_text(encoding="utf-8").splitlines())
	}
	return LoadedIndex(index_dir, config, manifest, chunks, vectors)


def check_effective_date(effective_date: Optional[str], as_of: date) -> tuple[bool, bool, str]:
	"""返回 (是否通过, 日期是否已验证, 原因)。没声明日期时通过但未验证；不推断日期。"""
	if effective_date is None:
		return True, False, "未验证：原文未声明 effective_date"
	try:
		starts = date.fromisoformat(effective_date)
	except ValueError:
		return False, False, f"effective_date {effective_date!r} 无法解析"
	if starts > as_of:
		return False, True, f"effective_date {effective_date} 晚于 as_of {as_of}，尚未生效"
	return True, True, f"effective_date {effective_date} 不晚于 as_of {as_of}"


def filter_decision(chunk: dict, role: str, as_of: date) -> dict:
	"""判断一块能否进入候选：role 在 allowed_roles、status 为 current、已声明的 effective_date 不晚于 as_of。"""
	roles = ", ".join(chunk["allowed_roles"])
	is_date_ok, is_date_verified, date_reason = check_effective_date(chunk["effective_date"], as_of)
	checks = [
		(role in chunk["allowed_roles"],
			f"角色 {role} 在 allowed_roles（{roles}）中" if role in chunk["allowed_roles"]
			else f"角色 {role} 不在 allowed_roles（{roles}）中"),
		(chunk["status"] == CURRENT_STATUS, f"status 为 {chunk['status']}" + ("" if chunk["status"] == CURRENT_STATUS
			else "，不是 current")),
		(is_date_ok, date_reason),
	]
	excluded_by = [reason for is_passed, reason in checks if not is_passed]
	# 排除记录只留块编号和筛选信息，不带无权读取或已废止的正文
	return {
		"chunk_id": chunk["chunk_id"],
		"decision": "exclude" if excluded_by else "keep",
		"status": chunk["status"],
		"allowed_roles": chunk["allowed_roles"],
		"effective_date": chunk["effective_date"],
		"effective_date_verified": is_date_verified,
		"reasons": [reason for _, reason in checks],
		"excluded_by": excluded_by,
	}


def validate_top_k(top_k: int) -> None:
	if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
		raise RetrievalError(f"top_k 必须是正整数：{top_k!r}")


def rank_chunks(candidates: list[dict], vectors: dict[str, list[float]], query_vector: list[float],
		top_k: int) -> list[tuple[dict, float]]:
	"""向量都已 L2 归一化，点积就是余弦相似度；分数高的在前，同分按 chunk_id 排，保证结果稳定。"""
	validate_top_k(top_k)
	scored = [
		(chunk, sum(a * b for a, b in zip(vectors[chunk["chunk_id"]], query_vector)))
		for chunk in candidates
	]
	scored.sort(key=lambda item: (-item[1], item[0]["chunk_id"]))
	return scored[:top_k]


def describe_match(rank: int, chunk: dict, score: float) -> dict:
	return {
		"rank": rank,
		"chunk_id": chunk["chunk_id"],
		"score": score,
		"text": chunk["text"],
		"path": chunk["path"],
		"document_id": chunk["document_id"],
		"version": chunk["version"],
		"section_id": chunk["section_id"],
		"section_title": chunk["section_title"],
		"start_char": chunk["start_char"],
		"end_char": chunk["end_char"],
		"status": chunk["status"],
		"allowed_roles": chunk["allowed_roles"],
		"effective_date": chunk["effective_date"],
	}


def retrieve(index: LoadedIndex, question: str, role: str, as_of: date, top_k: int,
		embedder: Optional[Embedder] = None) -> dict:
	"""检索入口，供后续问答程序调用。embedder 可传入已加载的模型复用；不传则在需要时加载。"""
	if role not in ROLES:
		raise RetrievalError(f"未知角色：{role!r}（允许：{', '.join(ROLES)}）")
	if not question.strip():
		raise RetrievalError("问题为空")
	validate_top_k(top_k)
	decisions = [filter_decision(chunk, role, as_of) for chunk in index.chunks]
	kept_ids = {decision["chunk_id"] for decision in decisions if decision["decision"] == "keep"}
	candidates = [chunk for chunk in index.chunks if chunk["chunk_id"] in kept_ids]
	result = base_result(index, question, role, as_of, top_k, decisions, candidates)
	if not candidates:
		result["empty_reason"] = f"没有角色 {role} 可读、status 为 current 且在 {as_of} 已生效的块；未计算问题向量"
		return result
	if embedder is None:
		embedder = Embedder(index.config)
	if embedder.revision != index.manifest["model"]["resolved_revision"]:
		raise RetrievalError(f"加载的模型 commit {embedder.revision} 与索引不一致")
	started = time.perf_counter()
	query_vector = embedder.encode_queries([question])[0]
	embedded = time.perf_counter()
	ranked = rank_chunks(candidates, index.vectors, query_vector, top_k)
	result["matches"] = [describe_match(rank, chunk, score) for rank, (chunk, score) in enumerate(ranked, 1)]
	result["counts"]["returned"] = len(ranked)
	result["timings_seconds"] = {
		"model_load": round(embedder.load_seconds, 3),
		"query_embedding": round(embedded - started, 4),
		"retrieval": round(time.perf_counter() - embedded, 4),
	}
	return result


def base_result(index: LoadedIndex, question: str, role: str, as_of: date, top_k: int,
		decisions: list[dict], candidates: list[dict]) -> dict:
	undated = [chunk["chunk_id"] for chunk in candidates if chunk["effective_date"] is None]
	return {
		"question": question,
		"role": role,
		"as_of": as_of.isoformat(),
		"top_k": top_k,
		"index": {
			"path": display_path(index.path),
			"manifest_sha256": hashlib.sha256((index.path / "manifest.json").read_bytes()).hexdigest(),
			"model_id": index.manifest["model"]["model_id"],
			"model_revision": index.manifest["model"]["resolved_revision"],
		},
		"counts": {"before_filter": len(index.chunks), "after_filter": len(candidates), "returned": 0},
		"matches": [],
		"empty_reason": None,
		"filtering": decisions,
		"unverified": [
			f"{chunk_id}：原文未声明 effective_date，无法确认在 {as_of} 是否已生效；按 status=current 和权限参与检索"
			for chunk_id in undated
		],
		"notes": [RELEVANCE_NOTE, "role 来自调用方传入的认证身份，问题文字不改变权限"],
		"timings_seconds": {"model_load": None, "query_embedding": None, "retrieval": None},
	}


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="先按角色/状态/日期筛选，再做向量检索")
	parser.add_argument("--index", required=True, help="索引目录，例如 artifacts/index.v2")
	parser.add_argument("--question", required=True)
	parser.add_argument("--role", required=True, choices=ROLES, help="调用方传入的认证角色")
	parser.add_argument("--as-of", required=True, type=date.fromisoformat, help="检索日期 YYYY-MM-DD")
	parser.add_argument("--top-k", required=True, type=int)
	parser.add_argument("--out", help="保存完整 JSON 结果；省略时打印到终端")
	return parser.parse_args()


def print_summary(result: dict) -> None:
	counts = result["counts"]
	print(f"问题：{result['question']}（role={result['role']}，as_of={result['as_of']}，top_k={result['top_k']}）")
	print(f"筛选前 {counts['before_filter']} 块 → 筛选后 {counts['after_filter']} 块 → 返回 {counts['returned']} 块")
	for decision in result["filtering"]:
		if decision["decision"] == "exclude":
			print(f"  排除 {decision['chunk_id']}：{'；'.join(decision['excluded_by'])}")
	for match in result["matches"]:
		label = f"{match['chunk_id']}（{match['section_title']}）"
		print(f"  #{match['rank']} {match['score']:.4f} {label}{match['text'][:30]}")
	if result["empty_reason"]:
		print(f"  空结果：{result['empty_reason']}")
	if result["unverified"]:
		print(f"  ⚠️ 日期有效性未验证：{len(result['unverified'])} 个候选块没有 effective_date")


def main() -> None:
	args = parse_args()
	out_path = Path(args.out) if args.out else None
	if out_path and out_path.exists():
		raise SystemExit(f"输出文件已存在，停止以免覆盖：{out_path}")
	try:
		result = retrieve(load_index(Path(args.index)), args.question, args.role, args.as_of, args.top_k)
	except (RetrievalError, EmbeddingError) as error:
		raise SystemExit(f"检索失败：{error}") from error
	print_summary(result)
	content = json.dumps(result, ensure_ascii=False, indent="\t") + "\n"
	if out_path is None:
		print(content)
		return
	out_path.parent.mkdir(parents=True, exist_ok=True)
	with out_path.open("x", encoding="utf-8") as file:
		file.write(content)
	print(f"结果：{out_path}")


if __name__ == "__main__":
	main()
