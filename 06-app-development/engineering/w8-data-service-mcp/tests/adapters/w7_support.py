"""第 07 步测试设施：在临时目录里复制或改写 W7 的 index.v2，以及一个【测试替身】向量化器。

- 所有改动只发生在临时目录的副本上，W7 原文件只读；
- VectorEchoEmbedder 不是模型：它把问题"编码"成索引里某一块已有的向量，用来在不加载模型的情况下
  跑通 W7 真实的筛选和排序代码。它只能证明连接模块的调用、转换和故障处理，不能当作真实检索证据。
真实模型的检索对照在 cli/policy_demo.py compare（单独运行，不属于普通单测）。
"""

import hashlib
import json
import shutil
from pathlib import Path

from carekind_w8.adapters.w7_loader import W7_DIR

REAL_INDEX: Path = W7_DIR / "artifacts" / "index.v2"
REAL_CONFIG: Path = W7_DIR / "rag" / "embedding_config.v2.json"
INDEX_FILES: tuple[str, ...] = ("manifest.json", "chunks.jsonl", "vectors.jsonl")


def read_jsonl(path: Path) -> list[dict]:
	return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def real_manifest() -> dict:
	return json.loads((REAL_INDEX / "manifest.json").read_text(encoding="utf-8"))


def real_chunks() -> dict[str, dict]:
	return {chunk["chunk_id"]: chunk for chunk in read_jsonl(REAL_INDEX / "chunks.jsonl")}


def copy_index(destination: Path) -> Path:
	destination.mkdir(parents=True)
	for name in INDEX_FILES:
		shutil.copyfile(REAL_INDEX / name, destination / name)
	return destination


def write_jsonl(path: Path, rows: list[dict]) -> None:
	path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def keep_only_chunks(index_dir: Path, chunk_ids: set[str]) -> None:
	"""只保留指定的块，并重算清单里的哈希和数量，让副本仍能通过 W7 的索引校验。"""
	for name in ("chunks.jsonl", "vectors.jsonl"):
		rows = [row for row in read_jsonl(index_dir / name) if row["chunk_id"] in chunk_ids]
		write_jsonl(index_dir / name, rows)
	manifest = json.loads((index_dir / "manifest.json").read_text(encoding="utf-8"))
	for name in ("chunks.jsonl", "vectors.jsonl"):
		manifest["outputs"][name]["sha256"] = hashlib.sha256((index_dir / name).read_bytes()).hexdigest()
		manifest["outputs"][name]["rows"] = len(chunk_ids)
	manifest["vector_count"] = len(chunk_ids)
	(index_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent="\t"), encoding="utf-8")


def edit_manifest_model(index_dir: Path, field: str, value: object) -> None:
	manifest = json.loads((index_dir / "manifest.json").read_text(encoding="utf-8"))
	manifest["model"][field] = value
	(index_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent="\t"), encoding="utf-8")


class VectorEchoEmbedder:
	"""【测试替身】问题的"向量"直接取索引里 echo_chunk_id 那一块的向量，所以那一块的分数是 1.0。"""

	def __init__(self, echo_chunk_id: str, revision: str | None = None) -> None:
		vectors = {row["chunk_id"]: row["vector"] for row in read_jsonl(REAL_INDEX / "vectors.jsonl")}
		self.vector: list[float] = vectors[echo_chunk_id]
		self.revision: str = revision or real_manifest()["model"]["resolved_revision"]
		self.load_seconds: float = 0.0
		self.encoded: list[str] = []

	def encode_queries(self, texts: list[str]) -> list[list[float]]:
		self.encoded += texts
		return [self.vector for _ in texts]


class CountingFactory:
	"""记录工厂被调用了几次；fail_with 不为 None 时模拟"模型缺失或加载失败"。"""

	def __init__(self, embedder: object | None = None, fail_with: Exception | None = None) -> None:
		self.embedder: object | None = embedder
		self.fail_with: Exception | None = fail_with
		self.calls: int = 0

	def __call__(self, config: object) -> object:
		self.calls += 1
		if self.fail_with is not None:
			raise self.fail_with
		return self.embedder
