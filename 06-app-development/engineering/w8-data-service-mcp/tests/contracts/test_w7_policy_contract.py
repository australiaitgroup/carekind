"""第 07 步：把 W7 连接模块接到第 05 步的 PolicySearchContract 上运行。

PolicySearchContract 的前三项要"预先放入片段"，那是内存 fake 的能力；W7 连接模块读的是真实索引，不能预置数据，
所以这三项在这里明确跳过（-v 输出会显示 skipped 和原因），不为了通过而把真实检索换成固定答案。
适用的部分照常复用：
- 故障约定 test_dependency_failure_is_not_an_empty_result：索引目录不存在 → DataAccessError；
- 形状约定 assert_policy_result_invariants：对两个角色、多个 top_k 的真实 W7 筛选和排序结果逐一检查。
问题向量化用的是【测试替身】VectorEchoEmbedder（不加载模型）；真实模型的对照见 cli/policy_demo.py compare。
"""

import tempfile
import unittest
from pathlib import Path

from carekind_w8.adapters.w7_policy import W7PolicySearch
from carekind_w8.domain.models import PolicyHit, PolicyIndexRef, SearchPolicyInput
from tests.adapters.w7_support import CountingFactory, VectorEchoEmbedder
from tests.contracts import seed
from tests.contracts.read_contracts import PolicySearchContract, assert_policy_result_invariants

NEEDS_PREPARED_HITS: str = "需要预先放入片段（fake 的能力）；W7 连接模块读真实索引，不能预置数据"


class W7PolicySearchContractTest(PolicySearchContract, unittest.TestCase):
	def build_policy_search(
		self, prepared: dict[tuple[str, str], tuple[PolicyHit, ...]], index: PolicyIndexRef, *, unavailable: bool = False,
	) -> W7PolicySearch:
		# prepared 和 index 是给 fake 用的，这里不使用；unavailable=True 时让索引目录不存在
		factory = CountingFactory(VectorEchoEmbedder("visiting@2.0:sec-02:000"))
		if not unavailable:
			return W7PolicySearch(embedder_factory=factory)
		missing = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step07-"))) / "no-index"
		return W7PolicySearch(index_dir=missing, embedder_factory=factory)

	@unittest.skip(NEEDS_PREPARED_HITS)
	def test_sources_and_unverified_dates_are_kept(self) -> None:
		...

	@unittest.skip(NEEDS_PREPARED_HITS)
	def test_top_k_limits_hits(self) -> None:
		...

	@unittest.skip(NEEDS_PREPARED_HITS)
	def test_no_match_is_a_normal_empty_result(self) -> None:
		...

	def test_result_invariants_hold_for_real_w7_filtering_and_ranking(self) -> None:
		search = self.build_policy_search({}, seed.POLICY_INDEX)
		for policy_role in ("family", "staff"):
			for top_k in (1, 3, 5, 10):
				with self.subTest(policy_role=policy_role, top_k=top_k):
					query = SearchPolicyInput(seed.POLICY_QUESTION, seed.POLICY_AS_OF, top_k)
					assert_policy_result_invariants(self, search.search(query, policy_role), query, policy_role)


if __name__ == "__main__":
	unittest.main()
