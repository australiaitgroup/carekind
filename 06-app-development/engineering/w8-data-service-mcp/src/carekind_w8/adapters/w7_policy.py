"""W8 第 07 步：PolicySearchPort 的真实实现，调用 W7 的 load_index() 和 retrieve()。

调用关系：W8 的查询（SearchPolicyInput + policy_role）→ W7PolicySearch.search()
→ W7 retrieve()：按角色 / status / 生效日期筛选 → 问题向量化 → 余弦相似度排序
→ w7_policy_mapping 转成 W8 的 PolicySearchResult。
筛选、向量化、排序全部是 W7 的代码；这里只负责找到 W7、管理索引和模型的生命周期、转换格式、把故障报成 DataAccessError。

生命周期：
- 导入本模块、创建 W7PolicySearch 都不读索引、不加载模型（也不导入 torch）；
- 第一次 search() 才导入 W7、读取并校验索引（W7 的哈希 / 模型版本 / 维度 / 编码配置检查）；
- 向量模型在 W7 真正需要给问题编码时才加载（没有候选块的查询不加载）；之后同一实例的查询复用索引和模型；
- 加载失败不缓存，下一次查询重新尝试。
模型只从本机缓存加载：加载前打开 Hugging Face 离线模式，不联网、不下载。不调用任何生成式模型，不生成回答。
"""

import os
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from carekind_w8.adapters.w7_loader import W7_DIR, W7Modules, load_w7_modules
from carekind_w8.adapters.w7_policy_mapping import to_policy_search_result
from carekind_w8.domain.models import POLICY_ROLE_BY_PRINCIPAL_ROLE, PolicySearchResult, SearchPolicyInput
from carekind_w8.ports.records import DataAccessError

POLICY_ROLES: frozenset[str] = frozenset(POLICY_ROLE_BY_PRINCIPAL_ROLE.values())
OFFLINE_VARIABLES: tuple[str, ...] = ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")
# W7 Embedder 只是一个有 revision、load_seconds、encode_queries 的对象；工厂接收 W7 的 EmbeddingConfig
EmbedderFactory = Callable[[object], object]


@dataclass(frozen=True)
class BridgeStats:
	"""这个连接实例做过的事：用来在课堂上看到"索引和模型只加载一次"。不属于对外结果。"""

	index_loads: int = 0
	model_loads: int = 0
	# W7 Embedder 自己记录的时间：只计构造 SentenceTransformer
	model_load_seconds: float | None = None
	# 连接模块量的整段准备时间：包括第一次导入 torch / sentence-transformers 和 W7 的版本核对
	model_prepare_seconds: float | None = None
	queries: int = 0
	last_query_seconds: float | None = None


def require_offline_mode() -> None:
	"""加载模型前打开离线模式。huggingface_hub 在导入时读取这个设置；如果它已经以联网模式导入，就拒绝加载。"""
	constants = sys.modules.get("huggingface_hub.constants")
	if constants is not None and not constants.HF_HUB_OFFLINE:
		raise DataAccessError("加载向量模型", "huggingface_hub 已以联网模式导入，拒绝加载以免下载模型")
	for name in OFFLINE_VARIABLES:
		os.environ[name] = "1"


def offline_w7_embedder(modules: W7Modules) -> EmbedderFactory:
	def build(config: object) -> object:
		require_offline_mode()
		return modules.embed_module.Embedder(config)

	return build


class LazyEmbedder:
	"""交给 W7 retrieve() 的 embedder。W7 只在有候选块时才读 revision、调用 encode_queries，那时才真正加载模型。"""

	def __init__(self, factory: EmbedderFactory, config: object, on_loaded: Callable[[float, float], None]) -> None:
		self._factory: EmbedderFactory = factory
		self._config: object = config
		self._on_loaded: Callable[[float, float], None] = on_loaded
		self._embedder: object | None = None
		self._lock: threading.Lock = threading.Lock()

	def loaded(self) -> object:
		with self._lock:
			if self._embedder is None:
				started = time.perf_counter()
				try:
					embedder = self._factory(self._config)
				except DataAccessError:
					raise
				except Exception as error:
					# 第三方库在模型缺失、缓存损坏时抛的异常类型不固定（OSError、RuntimeError、W7 的 EmbeddingError 等），
					# 所以这里统一接住并转成 DataAccessError 再抛出（不是吞掉）；原因留在 __cause__ 给排查用
					raise DataAccessError("加载向量模型", f"模型缺失或加载失败（{type(error).__name__}）") from error
				self._embedder = embedder
				self._on_loaded(float(embedder.load_seconds), time.perf_counter() - started)
			return self._embedder

	@property
	def revision(self) -> str:
		return self.loaded().revision

	@property
	def load_seconds(self) -> float:
		return self.loaded().load_seconds

	def encode_queries(self, texts: list[str]) -> list[list[float]]:
		return self.loaded().encode_queries(texts)


class W7PolicySearch:
	"""PolicySearchPort 的 W7 实现。policy_role 由可信上层传入（第 07 步的演示里由老师指定），不从问题文字推断。"""

	def __init__(
		self,
		w7_dir: Path = W7_DIR,
		*,
		index_dir: Path | None = None,
		config_path: Path | None = None,
		embedder_factory: EmbedderFactory | None = None,
	) -> None:
		self._w7_dir: Path = w7_dir
		self._index_dir: Path | None = index_dir
		self._config_path: Path | None = config_path
		self._embedder_factory: EmbedderFactory | None = embedder_factory
		self._lock: threading.Lock = threading.Lock()
		self._index: object | None = None
		self._embedder: LazyEmbedder | None = None
		self._stats: BridgeStats = BridgeStats()

	@property
	def stats(self) -> BridgeStats:
		return self._stats

	def search(self, query: SearchPolicyInput, policy_role: str) -> PolicySearchResult:
		if policy_role not in POLICY_ROLES:
			raise ValueError("policy_role 必须由可信身份映射得到（family 或 staff）")
		modules = load_w7_modules(self._w7_dir)
		index, embedder = self._prepare(modules)
		started = time.perf_counter()
		raw = self._retrieve(modules, index, embedder, query, policy_role)
		elapsed = time.perf_counter() - started
		self._stats = replace(self._stats, queries=self._stats.queries + 1, last_query_seconds=elapsed)
		return to_policy_search_result(raw, query, policy_role)

	def _prepare(self, modules: W7Modules) -> tuple[object, LazyEmbedder]:
		with self._lock:
			if self._index is None:
				self._index = self._load_index(modules)
				self._stats = replace(self._stats, index_loads=self._stats.index_loads + 1)
			if self._embedder is None:
				factory = self._embedder_factory or offline_w7_embedder(modules)
				self._embedder = LazyEmbedder(factory, self._index.config, self._record_model_load)
			return self._index, self._embedder

	def _record_model_load(self, load_seconds: float, prepare_seconds: float) -> None:
		self._stats = replace(
			self._stats, model_loads=self._stats.model_loads + 1,
			model_load_seconds=load_seconds, model_prepare_seconds=prepare_seconds,
		)

	def _load_index(self, modules: W7Modules) -> object:
		retrieve_module = modules.retrieve_module
		index_dir = self._index_dir or modules.default_index_dir
		config_path = self._config_path or modules.default_config_path
		try:
			return retrieve_module.load_index(index_dir, config_path)
		except (retrieve_module.RetrievalError, retrieve_module.IndexBuildError, retrieve_module.EmbeddingError,
				OSError, ValueError, KeyError, TypeError) as error:
			# 清单缺失、哈希不符、模型版本 / 维度 / 编码配置与索引不一致、文件损坏：都不能当成"没有匹配"
			raise DataAccessError("加载 W7 索引", f"索引缺失、损坏或与向量化配置不一致（{type(error).__name__}）") from error

	@staticmethod
	def _retrieve(
		modules: W7Modules, index: object, embedder: LazyEmbedder, query: SearchPolicyInput, policy_role: str,
	) -> dict:
		retrieve_module = modules.retrieve_module
		try:
			return retrieve_module.retrieve(index, query.question, policy_role, query.as_of, query.top_k, embedder=embedder)
		except DataAccessError:
			raise
		except (retrieve_module.RetrievalError, retrieve_module.EmbeddingError, OSError) as error:
			# 例如加载的模型版本与索引不一致、问题超过模型 token 上限、检索中途读不到清单
			raise DataAccessError("执行 W7 检索", f"检索没有完成（{type(error).__name__}）") from error
