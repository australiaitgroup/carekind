"""第 07 步：W7 连接模块（W7PolicySearch）和结果转换的专项测试。不加载真实向量模型。

这里用到的 W7 筛选、排序、索引校验都是 W7 的真实代码；只有"问题向量化"换成了【测试替身】VectorEchoEmbedder。
所以这些测试证明的是：连接模块正确调用 W7、正确转换字段、只保留返回片段的说明、空结果和故障分得清。
它们不能证明真实模型的检索质量；真实检索对照见 cli/policy_demo.py compare。
"""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from carekind_w8.adapters.w7_policy import W7PolicySearch
from carekind_w8.adapters.w7_policy_mapping import to_policy_search_result
from carekind_w8.domain.models import SearchPolicyInput
from carekind_w8.ports.records import DataAccessError, no_match_reason, unverified_effective_date_notes
from tests.adapters.w7_support import (
	CountingFactory,
	VectorEchoEmbedder,
	copy_index,
	edit_manifest_model,
	keep_only_chunks,
	real_chunks,
	real_manifest,
)
from tests.contracts.read_contracts import assert_policy_result_invariants

QUESTION: str = "家属探访需要提前多久预约？"
AS_OF: date = date(2026, 12, 14)
BOOKING_CHUNK: str = "visiting@2.0:sec-02:000"
STAFF_ONLY_CHUNK: str = "staff-roster@1.0:sec-01:000"
RETIRED_CHUNK: str = "visiting@1.0:sec-01:000"


class W7BridgeCase(unittest.TestCase):
	def temporary_directory(self) -> Path:
		return Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step07-")))

	def bridge(self, echo_chunk: str = BOOKING_CHUNK, **options: object) -> tuple[W7PolicySearch, CountingFactory]:
		factory = CountingFactory(VectorEchoEmbedder(echo_chunk))
		return W7PolicySearch(embedder_factory=factory, **options), factory


class ResultConversionTest(W7BridgeCase):
	def test_fields_come_from_the_real_index_record(self) -> None:
		search, _ = self.bridge()
		query = SearchPolicyInput(QUESTION, AS_OF, 3)
		result = search.search(query, "family")
		assert_policy_result_invariants(self, result, query, "family")
		top = result.hits[0]
		chunk = real_chunks()[BOOKING_CHUNK]
		self.assertEqual((top.rank, top.source.chunk_id), (1, BOOKING_CHUNK))
		self.assertAlmostEqual(top.relevance_score, 1.0, places=6)
		self.assertEqual(top.text, chunk["text"])
		self.assertEqual(
			(top.source.document_id, top.source.document_version, top.source.section_id, top.source.section_title,
				top.source.path, top.source.start_char, top.source.end_char),
			(chunk["document_id"], chunk["version"], chunk["section_id"], chunk["section_title"],
				chunk["path"], chunk["start_char"], chunk["end_char"]),
		)
		model = real_manifest()["model"]
		self.assertEqual((result.index.index_path, result.index.model_id, result.index.model_revision),
			("artifacts/index.v2", model["model_id"], model["resolved_revision"]))
		self.assertEqual(len(result.index.manifest_sha256), 64)

	def test_scores_keep_w7_order_and_retired_or_foreign_chunks_never_return(self) -> None:
		search, _ = self.bridge()
		query = SearchPolicyInput(QUESTION, AS_OF, 10)
		family = search.search(query, "family")
		scores = [hit.relevance_score for hit in family.hits]
		self.assertEqual(scores, sorted(scores, reverse=True))
		returned = {hit.source.chunk_id for hit in family.hits}
		self.assertNotIn(STAFF_ONLY_CHUNK, returned)
		self.assertNotIn(RETIRED_CHUNK, returned)
		self.assertIn(STAFF_ONLY_CHUNK, {hit.source.chunk_id for hit in search.search(query, "staff").hits})

	def test_missing_effective_date_stays_unverified(self) -> None:
		search, _ = self.bridge()
		query = SearchPolicyInput(QUESTION, AS_OF, 2)
		result = search.search(query, "family")
		self.assertEqual([(hit.effective_date, hit.effective_date_verified) for hit in result.hits], [(None, False)] * 2)
		self.assertEqual(len(result.unverified), 2)
		# 和内存 fake 用同一个函数生成说明（ports/records.py），不照抄 W7 的列表
		self.assertEqual(result.unverified, unverified_effective_date_notes(result.hits, AS_OF))
		self.assertIn("relevance_score 只表示", result.relevance_note)

	def test_unverified_notes_only_cover_returned_hits(self) -> None:
		# staff 的候选块有 4 个没写日期；只返回 1 块时，其余 3 块的编号不能出现在结果里
		search, _ = self.bridge()
		query = SearchPolicyInput(QUESTION, AS_OF, 1)
		result = search.search(query, "staff")
		self.assertEqual([hit.source.chunk_id for hit in result.hits], [BOOKING_CHUNK])
		self.assertEqual(len(result.unverified), 1)
		self.assertTrue(result.unverified[0].startswith(BOOKING_CHUNK + "："))
		self.assertNotIn(STAFF_ONLY_CHUNK, repr(result))

	def test_internal_diagnostics_are_not_exposed(self) -> None:
		search, _ = self.bridge()
		text = repr(search.search(SearchPolicyInput(QUESTION, AS_OF, 3), "staff"))
		for internal in ("filtering", "excluded_by", "before_filter", "after_filter", "timings", RETIRED_CHUNK):
			self.assertNotIn(internal, text)


class MappingContractTest(unittest.TestCase):
	"""直接给转换函数喂 W7 形状的 dict（【测试替身】），检查 W7 输出不合约定时报错而不是悄悄修补。"""

	def raw(self, **changes: object) -> dict:
		match = {
			"rank": 1, "chunk_id": "doc@1.0:sec-01:000", "score": 0.5, "text": "合成测试文字。", "path": "corpus/doc.md",
			"document_id": "doc", "version": "1.0", "section_id": "sec-01", "section_title": "测试", "start_char": 0,
			"end_char": 7, "status": "current", "allowed_roles": ["family"], "effective_date": "2026-01-01",
		}
		raw = {
			"question": QUESTION, "role": "family", "as_of": AS_OF.isoformat(), "top_k": 3, "matches": [match],
			"index": {"path": "x", "manifest_sha256": "0" * 64, "model_id": "m", "model_revision": "r"},
			"empty_reason": None, "unverified": [], "filtering": [], "counts": {},
		}
		raw.update(changes)
		return raw

	def convert(self, raw: dict) -> object:
		return to_policy_search_result(raw, SearchPolicyInput(QUESTION, AS_OF, 3), "family")

	def test_declared_effective_date_becomes_verified(self) -> None:
		hit = self.convert(self.raw()).hits[0]
		self.assertEqual((hit.effective_date, hit.effective_date_verified), (date(2026, 1, 1), True))

	def test_contract_violations_raise_data_access_error(self) -> None:
		base_match = self.raw()["matches"][0]
		broken = {
			"缺字段": self.raw(matches=[{k: v for k, v in base_match.items() if k != "path"}]),
			"排名不连续": self.raw(matches=[base_match | {"rank": 2}]),
			"角色回显不一致": self.raw(role="staff"),
			"不该返回的角色": self.raw(matches=[base_match | {"allowed_roles": ["staff"]}]),
			"缺未验证说明": self.raw(matches=[base_match | {"effective_date": None}]),
			"空结果没原因": self.raw(matches=[]),
		}
		for label, raw in broken.items():
			with self.subTest(label), self.assertRaises(DataAccessError):
				self.convert(raw)


class EmptyResultAndFaultTest(W7BridgeCase):
	def test_no_candidate_is_a_normal_empty_result_without_loading_the_model(self) -> None:
		index_dir = copy_index(self.temporary_directory() / "index")
		keep_only_chunks(index_dir, {STAFF_ONLY_CHUNK})
		search, factory = self.bridge(index_dir=index_dir)
		query = SearchPolicyInput(QUESTION, AS_OF, 3)
		result = search.search(query, "family")
		assert_policy_result_invariants(self, result, query, "family")
		self.assertEqual((result.hits, result.unverified), ((), ()))
		self.assertEqual(result.no_match_reason, no_match_reason("family", AS_OF))
		self.assertEqual((factory.calls, search.stats.model_loads), (0, 0))

	def test_broken_indexes_raise_instead_of_returning_empty(self) -> None:
		def tamper_vectors(index_dir: Path) -> None:
			path = index_dir / "vectors.jsonl"
			path.write_text(path.read_text(encoding="utf-8").replace("0.0", "0.1", 1), encoding="utf-8")

		cases = {
			"清单缺失": lambda index_dir: (index_dir / "manifest.json").unlink(),
			"向量被改动（哈希不符）": tamper_vectors,
			"模型版本与配置不一致": lambda index_dir: edit_manifest_model(index_dir, "model_revision", "0" * 40),
			"维度与配置不一致": lambda index_dir: edit_manifest_model(index_dir, "dimension", 768),
		}
		for label, damage in cases.items():
			with self.subTest(label):
				index_dir = copy_index(self.temporary_directory() / "index")
				damage(index_dir)
				search, factory = self.bridge(index_dir=index_dir)
				with self.assertRaises(DataAccessError) as caught:
					search.search(SearchPolicyInput(QUESTION, AS_OF, 3), "family")
				self.assertEqual(caught.exception.operation, "加载 W7 索引")
				self.assertEqual(factory.calls, 0)

	def test_missing_config_raises(self) -> None:
		search, _ = self.bridge(config_path=self.temporary_directory() / "missing.json")
		with self.assertRaises(DataAccessError):
			search.search(SearchPolicyInput(QUESTION, AS_OF, 3), "family")

	def test_model_failure_raises_and_is_not_cached(self) -> None:
		factory = CountingFactory(fail_with=OSError("本机缓存里没有模型"))
		search = W7PolicySearch(embedder_factory=factory)
		for _ in range(2):
			with self.assertRaises(DataAccessError) as caught:
				search.search(SearchPolicyInput(QUESTION, AS_OF, 3), "family")
			self.assertEqual(caught.exception.operation, "加载向量模型")
		self.assertEqual((factory.calls, search.stats.model_loads), (2, 0))

	def test_model_revision_mismatch_raises(self) -> None:
		factory = CountingFactory(VectorEchoEmbedder(BOOKING_CHUNK, revision="0" * 40))
		with self.assertRaises(DataAccessError) as caught:
			W7PolicySearch(embedder_factory=factory).search(SearchPolicyInput(QUESTION, AS_OF, 3), "family")
		self.assertEqual(caught.exception.operation, "执行 W7 检索")

	def test_role_must_be_a_mapped_policy_role(self) -> None:
		search, _ = self.bridge()
		with self.assertRaises(ValueError):
			search.search(SearchPolicyInput(QUESTION, AS_OF, 3), "admin")


class LifecycleTest(W7BridgeCase):
	def test_same_instance_reuses_index_and_model(self) -> None:
		search, factory = self.bridge()
		for role in ("family", "staff", "family"):
			search.search(SearchPolicyInput(QUESTION, AS_OF, 3), role)
		self.assertEqual((search.stats.index_loads, search.stats.model_loads, search.stats.queries), (1, 1, 3))
		self.assertEqual(factory.calls, 1)
		self.assertEqual(len(factory.embedder.encoded), 3)

	def test_creating_the_bridge_loads_nothing(self) -> None:
		search, factory = self.bridge()
		self.assertEqual((search.stats.index_loads, search.stats.model_loads, factory.calls), (0, 0, 0))


if __name__ == "__main__":
	unittest.main()
