"""第 11 步：读取 chunks，用 rag/embed.py 计算真实向量，生成本地索引目录。

输出目录包含 vectors.jsonl（chunk_id + vector）、chunks.jsonl（完整 chunk 记录）和 manifest.json。
先在同级临时目录里构建并验证，全部通过后才改名为正式目录；失败时删除临时目录，修复后可以直接重跑。
在课程目录运行：
	python3 -m rag.build_index --chunks artifacts/chunks.v2.jsonl --out artifacts/index.v2
"""

import argparse
import hashlib
import json
import shutil
import tempfile
import time
from dataclasses import fields
from datetime import datetime
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Callable

from rag.chunk import Chunk
from rag.embed import (
	COURSE_DIR, DEFAULT_EMBEDDING_CONFIG, Embedder, EmbeddingError, check_vector, load_embedding_config,
)

FROZEN_MANIFEST: Path = COURSE_DIR / "eval" / "frozen.v2.json"
CHUNK_FIELDS: tuple[str, ...] = tuple(field.name for field in fields(Chunk))
CODE_FILES: tuple[str, ...] = ("rag/embed.py", "rag/build_index.py")
LIBRARIES: tuple[str, ...] = ("sentence-transformers", "transformers", "torch")


class IndexBuildError(Exception):
	"""输入核对或索引验证没通过。"""


def sha256_of(path: Path) -> str:
	return hashlib.sha256(path.read_bytes()).hexdigest()


def display_path(path: Path) -> str:
	resolved = path.resolve()
	return (resolved.relative_to(COURSE_DIR) if resolved.is_relative_to(COURSE_DIR) else resolved).as_posix()


def read_chunks(path: Path) -> list[dict]:
	chunks = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
	for line_no, chunk in enumerate(chunks, 1):
		missing = [name for name in CHUNK_FIELDS if name not in chunk]
		if missing:
			raise IndexBuildError(f"{path} 第 {line_no} 行缺少字段：{', '.join(missing)}")
	ids = [chunk["chunk_id"] for chunk in chunks]
	if not ids or len(ids) != len(set(ids)):
		raise IndexBuildError(f"{path} 没有 chunk 或 chunk_id 重复")
	return chunks


def verify_inputs(chunks_path: Path) -> tuple[dict, list[dict]]:
	"""开跑前核对：chunks 与其构建清单一致，切块时的政策与当前文件、eval/frozen.v2.json 一致。"""
	manifest_path = chunks_path.with_suffix(".manifest.json")
	if not chunks_path.is_file() or not manifest_path.is_file():
		raise IndexBuildError(f"找不到 {chunks_path} 或它的构建清单 {manifest_path}")
	chunks_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
	frozen_corpus = {
		entry["path"]: entry["sha256"]
		for entry in json.loads(FROZEN_MANIFEST.read_text(encoding="utf-8"))["fixed_conditions"]["corpus"]
	}
	problems = []
	if sha256_of(chunks_path) != chunks_manifest["output"]["sha256"]:
		problems.append(f"{chunks_path} 的哈希与构建清单不一致")
	for entry in chunks_manifest["inputs"]:
		actual = sha256_of(COURSE_DIR / entry["path"])
		if actual != entry["sha256"]:
			problems.append(f"{entry['path']} 在切块之后被改过")
		if actual != frozen_corpus.get(entry["path"]):
			problems.append(f"{entry['path']} 与 eval/frozen.v2.json 的语料 v2 不一致")
	if {entry["path"] for entry in chunks_manifest["inputs"]} != set(frozen_corpus):
		problems.append("切块输入的政策文件集合与 eval/frozen.v2.json 不一致")
	chunks = read_chunks(chunks_path)
	if len(chunks) != chunks_manifest["output"]["total_chunks"]:
		problems.append(f"chunk 数 {len(chunks)} 与构建清单 {chunks_manifest['output']['total_chunks']} 不一致")
	if problems:
		raise IndexBuildError("输入核对没通过：\n" + "\n".join(f"  - {problem}" for problem in problems))
	return chunks_manifest, chunks


def write_jsonl(path: Path, rows: list[dict]) -> None:
	with path.open("x", encoding="utf-8") as file:
		file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def verify_index(index_dir: Path, chunks: list[dict], dimension: int, is_normalized: bool) -> None:
	"""从磁盘重新读取索引，确认向量、原文和元数据能按 chunk_id 对上，manifest 的哈希可核对。"""
	vectors = [json.loads(line) for line in (index_dir / "vectors.jsonl").read_text(encoding="utf-8").splitlines()]
	saved_chunks = read_chunks(index_dir / "chunks.jsonl")
	manifest = json.loads((index_dir / "manifest.json").read_text(encoding="utf-8"))
	vector_ids = [row["chunk_id"] for row in vectors]
	expected_ids = [chunk["chunk_id"] for chunk in chunks]
	if vector_ids != expected_ids or len(set(vector_ids)) != len(vector_ids):
		raise IndexBuildError("vectors.jsonl 的 chunk_id 与输入不一致、缺失或重复")
	if saved_chunks != chunks:
		raise IndexBuildError("chunks.jsonl 重新读取后与输入 chunk 不一致")
	for row in vectors:
		try:
			check_vector(row["vector"], dimension, is_normalized)
		except EmbeddingError as error:
			raise IndexBuildError(f"{row['chunk_id']}：{error}") from error
	for name, entry in manifest["outputs"].items():
		if sha256_of(index_dir / name) != entry["sha256"]:
			raise IndexBuildError(f"manifest 中 {name} 的哈希与文件不一致")
	if manifest["vector_count"] != len(vectors):
		raise IndexBuildError("manifest 的 vector_count 与 vectors.jsonl 行数不一致")


def build_manifest(config_path: Path, chunks_path: Path, chunks_manifest: dict, embedder: Embedder,
		chunks: list[dict], timings: dict[str, float], index_dir: Path) -> dict:
	raw_config = json.loads(config_path.read_text(encoding="utf-8"))
	chunk_ids = [chunk["chunk_id"] for chunk in chunks]
	token_counts = dict(zip(chunk_ids, embedder.token_counts([chunk["text"] for chunk in chunks])))
	file_entry = lambda path: {"path": display_path(path), "sha256": sha256_of(path)}
	return {
		"index_version": "v2",
		"built_at": datetime.now().astimezone().isoformat(timespec="seconds"),
		"vector_count": len(chunks),
		"model": {
			"model_id": embedder.config.model_id,
			"model_revision": embedder.config.model_revision,
			"resolved_revision": embedder.revision,
			"dimension": embedder.dimension,
			"max_seq_length": embedder.config.max_seq_length,
			"device": embedder.config.device,
			"library_versions": {name: package_version(name) for name in LIBRARIES},
		},
		"encoding": {
			name: raw_config[name]
			for name in ("document_prompt", "query_prompt", "normalize_embeddings", "normalization", "similarity",
				"batch_size", "truncation", "encoding_note")
		} | {"token_counts": token_counts},
		"timings_seconds": {name: round(seconds, 3) for name, seconds in timings.items()},
		"inputs": {
			"chunks": file_entry(chunks_path) | {"count": len(chunks)},
			"chunks_manifest": file_entry(chunks_path.with_suffix(".manifest.json")),
			"corpus": [{"path": entry["path"], "sha256": entry["sha256"]} for entry in chunks_manifest["inputs"]],
			"frozen": file_entry(FROZEN_MANIFEST),
		},
		"code": {"embedding_config": file_entry(config_path)} | {
			Path(path).stem: file_entry(COURSE_DIR / path) for path in CODE_FILES
		},
		"outputs": {
			name: {"sha256": sha256_of(index_dir / name), "rows": len(chunks)}
			for name in ("vectors.jsonl", "chunks.jsonl")
		},
	}


def build_index(chunks_path: Path, out_dir: Path, config_path: Path,
		make_embedder: Callable[..., Embedder] = Embedder) -> dict:
	if out_dir.exists():
		raise IndexBuildError(f"输出目录已存在，停止以免覆盖：{out_dir}")
	config = load_embedding_config(config_path)
	chunks_manifest, chunks = verify_inputs(chunks_path)
	out_dir.parent.mkdir(parents=True, exist_ok=True)
	staging = Path(tempfile.mkdtemp(prefix=f".{out_dir.name}.building-", dir=out_dir.parent))
	try:
		embedder = make_embedder(config)
		started = time.perf_counter()
		vectors = embedder.encode_documents([chunk["text"] for chunk in chunks])
		timings = {"model_load": embedder.load_seconds, "embed_chunks": time.perf_counter() - started}
		write_jsonl(staging / "vectors.jsonl", [
			{"chunk_id": chunk["chunk_id"], "vector": vector} for chunk, vector in zip(chunks, vectors)
		])
		write_jsonl(staging / "chunks.jsonl", chunks)
		manifest = build_manifest(config_path, chunks_path, chunks_manifest, embedder, chunks, timings, staging)
		(staging / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent="\t") + "\n")
		verify_index(staging, chunks, embedder.dimension, config.normalize_embeddings)
		if out_dir.exists():
			raise IndexBuildError(f"构建期间出现了同名输出目录：{out_dir}")
		staging.rename(out_dir)
	except BaseException:
		# 任何失败（包括 Ctrl-C）都删掉未完成的临时目录，修复后可以直接重跑
		shutil.rmtree(staging, ignore_errors=True)
		if staging.exists():
			print(f"⚠️ 未能删除临时目录，请手动删除：{staging}")
		raise
	return manifest


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(description="用真实向量模型为 chunks 建本地索引")
	parser.add_argument("--chunks", required=True, help="切块结果 JSONL（同名 .manifest.json 必须存在）")
	parser.add_argument("--out", required=True, help="索引输出目录，已存在则停止")
	parser.add_argument("--config", default=str(DEFAULT_EMBEDDING_CONFIG), help="向量化配置")
	return parser.parse_args()


def main() -> None:
	args = parse_args()
	try:
		manifest = build_index(Path(args.chunks), Path(args.out), Path(args.config))
	except (IndexBuildError, EmbeddingError) as error:
		raise SystemExit(f"建索引失败：{error}") from error
	model = manifest["model"]
	print(f"模型 {model['model_id']}@{model['resolved_revision'][:12]}，维度 {model['dimension']}，"
		f"{manifest['encoding']['normalization']} 归一化")
	print(f"向量 {manifest['vector_count']} 条 → {args.out}（加载 {manifest['timings_seconds']['model_load']} s，"
		f"编码 {manifest['timings_seconds']['embed_chunks']} s）")
	print("验证通过：chunk_id 一一对应且不重复、维度一致、数值有限、长度为 1、重新读取一致、manifest 哈希可核对")


if __name__ == "__main__":
	main()
