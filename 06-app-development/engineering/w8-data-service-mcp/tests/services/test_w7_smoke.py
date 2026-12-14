"""真实 W7 检索冒烟测试（选择性运行）：经 searchPolicy service 调用真实 W7PolicySearch，向量模型只从本机缓存离线加载。

默认跳过，不随普通单元测试运行。运行方法（W8 目录）：
	W8_RUN_W7_SMOKE=1 .venv/bin/python -m unittest tests.services.test_w7_smoke -v
只断言结构和角色：角色传到 W7、片段出处和未核实说明保留、员工专用片段不会出现在 family 结果里。
不断言具体排名或分数（那是第 07 步 policy_demo compare 的工作）。
"""

import os
import unittest
from datetime import date

from carekind_w8.access.audit import AuditRecorder
from carekind_w8.access.identity import TrustedIdentity
from carekind_w8.domain.models import RELEVANCE_NOTE
from carekind_w8.services.policy_search import PolicySearchService
from tests.access.support import CLOCK, identity
from tests.fakes.memory_writing import InMemoryDraftStore

FAMILY_QUESTION: str = "家属探访需要提前多久预约？"
STAFF_QUESTION: str = "员工在哪里查看排班？"
AS_OF: str = date(2026, 12, 14).isoformat()


@unittest.skipUnless(os.environ.get("W8_RUN_W7_SMOKE") == "1", "设置 W8_RUN_W7_SMOKE=1 才运行真实 W7 检索")
class W7SmokeTest(unittest.TestCase):
	@classmethod
	def setUpClass(cls) -> None:
		from carekind_w8.adapters.w7_policy import W7PolicySearch, require_offline_mode
		require_offline_mode()
		# 整个测试类共用一个 W7PolicySearch：模型只加载一次
		cls.store = InMemoryDraftStore()
		cls.service = PolicySearchService(W7PolicySearch(), AuditRecorder(cls.store, CLOCK))

	def search(self, who: TrustedIdentity, request_id: str, question: str) -> object:
		return self.service.search_policy(who, request_id, {"question": question, "as_of": AS_OF, "top_k": 3})

	def test_family_and_staff_through_real_w7(self) -> None:
		family = self.search(identity("FAMILY-A01"), "REQ-S-0001", FAMILY_QUESTION)
		staff = self.search(identity("STAFF-A1"), "REQ-S-0002", STAFF_QUESTION)
		self.assertEqual((family.policy_role, staff.policy_role), ("family", "staff"))
		for result in (family, staff):
			self.assertEqual(result.relevance_note, RELEVANCE_NOTE)
			self.assertGreater(len(result.hits), 0)
			self.assertTrue(all(hit.source.chunk_id for hit in result.hits))
		self.assertFalse(any(hit.source.chunk_id.startswith("staff-") for hit in family.hits))
		events = self.store.audit_events()
		self.assertEqual([event.outcome for event in events][-2:], ["allowed", "allowed"])
		self.assertEqual(events[-2].resource_ids, tuple(hit.source.chunk_id for hit in family.hits))


if __name__ == "__main__":
	unittest.main()
