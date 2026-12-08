"""加载本地向量模型并把文本编码成向量；第 11 步建索引和第 12 步处理问题共用这一个入口。

所有模型参数都从 rag/embedding_config.v2.json 读取。模型固定到配置里的 commit，
加载后核对实际 snapshot；文档和问题按模型卡用同一种方式编码（不加前缀），并做 L2 归一化。
"""

import json
import math
import time
from dataclasses import dataclass
from pathlib import Path

COURSE_DIR: Path = Path(__file__).resolve().parent.parent
DEFAULT_EMBEDDING_CONFIG: Path = COURSE_DIR / "rag" / "embedding_config.v2.json"
NORM_TOLERANCE: float = 1e-3


class EmbeddingError(Exception):
	"""模型版本不符、文本过长或向量不合格。出现时停止，不返回可疑向量。"""


@dataclass(frozen=True)
class EmbeddingConfig:
	config_version: str
	model_id: str
	model_revision: str
	device: str
	expected_dimension: int
	max_seq_length: int
	batch_size: int
	normalize_embeddings: bool
	document_prompt: str
	query_prompt: str


def load_embedding_config(path: Path = DEFAULT_EMBEDDING_CONFIG) -> EmbeddingConfig:
	raw = json.loads(path.read_text(encoding="utf-8"))
	if raw.get("truncation") != "forbidden":
		raise EmbeddingError(f"只支持 truncation=forbidden：{path}")
	return EmbeddingConfig(**{name: raw[name] for name in EmbeddingConfig.__dataclass_fields__})


def resolved_revision(model_id: str, revision: str) -> str:
	"""从本地缓存路径 snapshots/<commit>/ 读出实际加载的 commit。"""
	from huggingface_hub import try_to_load_from_cache

	cached = try_to_load_from_cache(model_id, "modules.json", revision=revision)
	if not isinstance(cached, str):
		raise EmbeddingError(f"本地缓存里找不到 {model_id}@{revision}")
	return Path(cached).parent.name


def check_vector(vector: list[float], dimension: int, is_normalized: bool) -> None:
	if len(vector) != dimension:
		raise EmbeddingError(f"向量维度是 {len(vector)}，应为 {dimension}")
	if not all(math.isfinite(value) for value in vector):
		raise EmbeddingError("向量里有 NaN 或无穷大")
	norm = math.sqrt(sum(value * value for value in vector))
	if norm == 0:
		raise EmbeddingError("向量长度为 0")
	if is_normalized and abs(norm - 1) > NORM_TOLERANCE:
		raise EmbeddingError(f"声明了 L2 归一化，但向量长度是 {norm:.6f}")


class Embedder:
	"""持有一个已加载的模型；load_seconds 记录加载耗时。"""

	def __init__(self, config: EmbeddingConfig) -> None:
		# 延迟导入：只读配置、不编码的代码不需要加载 torch
		from sentence_transformers import SentenceTransformer

		self.config = config
		started = time.perf_counter()
		self.model = SentenceTransformer(config.model_id, revision=config.model_revision, device=config.device)
		self.load_seconds = time.perf_counter() - started
		self.model.max_seq_length = config.max_seq_length
		self.revision = resolved_revision(config.model_id, config.model_revision)
		if self.revision != config.model_revision:
			raise EmbeddingError(f"实际加载的 commit {self.revision} 与配置 {config.model_revision} 不一致")
		self.dimension = self.model.get_sentence_embedding_dimension()
		if self.dimension != config.expected_dimension:
			raise EmbeddingError(f"模型维度 {self.dimension} 与配置 {config.expected_dimension} 不一致")

	def token_counts(self, texts: list[str]) -> list[int]:
		return [len(self.model.tokenizer(text)["input_ids"]) for text in texts]

	def encode_documents(self, texts: list[str]) -> list[list[float]]:
		return self._encode(texts, self.config.document_prompt)

	def encode_queries(self, texts: list[str]) -> list[list[float]]:
		return self._encode(texts, self.config.query_prompt)

	def _encode(self, texts: list[str], prompt: str) -> list[list[float]]:
		# 模型只看前 max_seq_length 个 token；超长文本被截断会悄悄丢内容，所以直接报错
		too_long = [count for count in self.token_counts([prompt + text for text in texts])
			if count > self.config.max_seq_length]
		if too_long:
			raise EmbeddingError(f"{len(too_long)} 段文本超过 {self.config.max_seq_length} 个 token：{too_long}")
		matrix = self.model.encode(
			texts,
			prompt=prompt or None,
			batch_size=self.config.batch_size,
			normalize_embeddings=self.config.normalize_embeddings,
			convert_to_numpy=True,
			show_progress_bar=False,
		)
		vectors = [[float(value) for value in row] for row in matrix]
		for vector in vectors:
			check_vector(vector, self.dimension, self.config.normalize_embeddings)
		return vectors
