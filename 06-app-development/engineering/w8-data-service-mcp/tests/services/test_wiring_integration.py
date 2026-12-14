"""真实存储集成：组装入口 build_read_session 读真实 fixtures JSON、把审计写进临时 SQLite。

政策检索仍注入 PreparedPolicySearch（不加载模型）；真实 W7 检索见 test_w7_smoke.py。
只读住户和任务：fixtures 不变；SQLite 里只增加审计，没有 Draft、版本或幂等记录。
"""

import tempfile
import unittest
from pathlib import Path

from carekind_w8.adapters.sqlite_store import read_database
from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.wiring import build_read_session, open_audit_store
from tests.access.support import CLOCK
from tests.adapters.support import REAL_FIXTURES, install_fault
from tests.contracts.seed import POLICY_INDEX
from tests.fakes.memory_reading import PreparedPolicySearch
from tests.services.support import POLICY_REQUEST, PREPARED


def fixture_bytes() -> dict[str, bytes]:
	return {path.name: path.read_bytes() for path in sorted(REAL_FIXTURES.glob("*.json"))}


class WiringIntegrationTest(unittest.TestCase):
	def setUp(self) -> None:
		self.database: Path = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="w8-step09-"))) / "audit.sqlite3"
		self.before: dict[str, bytes] = fixture_bytes()

	def session(self, principal_id: str) -> object:
		return build_read_session(principal_id, open_audit_store(self.database), clock=CLOCK,
			policy_search=PreparedPolicySearch(PREPARED, POLICY_INDEX))

	def test_real_json_and_sqlite_audit(self) -> None:
		a1, a2, family = self.session("STAFF-A1"), self.session("STAFF-A2"), self.session("FAMILY-A01")
		self.assertEqual(a1.services.residents.get_resident_context(a1.identity, "REQ-I-0001",
			{"resident_id": "RES-A01"}).resident_id, "RES-A01")
		with self.assertRaises(ContractError):
			a1.services.residents.get_resident_context(a1.identity, "REQ-I-0002", {"resident_id": "RES-A03"})
		a1_tasks = a1.services.tasks.get_shift_tasks(a1.identity, "REQ-I-0003", {"shift_id": "SHIFT-A-AM"})
		a2_tasks = a2.services.tasks.get_shift_tasks(a2.identity, "REQ-I-0004", {"shift_id": "SHIFT-A-AM"})
		self.assertEqual([task.task_id for task in a1_tasks.tasks], ["TASK-A01", "TASK-A02"])
		self.assertEqual([task.task_id for task in a2_tasks.tasks], ["TASK-A03"])
		family.services.policy.search_policy(family.identity, "REQ-I-0005", POLICY_REQUEST)
		contents = read_database(self.database)
		self.assertEqual([(event.request_id, event.outcome) for event in contents.audit_events],
			[("REQ-I-0001", "allowed"), ("REQ-I-0002", "denied"), ("REQ-I-0003", "allowed"),
				("REQ-I-0004", "allowed"), ("REQ-I-0005", "allowed")])
		self.assertEqual((contents.drafts, contents.versions, contents.idempotency_records), ((), (), ()))
		self.assertEqual(fixture_bytes(), self.before)

	def test_reopening_appends_instead_of_replacing(self) -> None:
		first = self.session("STAFF-A1")
		first.services.residents.get_resident_context(first.identity, "REQ-I-0001", {"resident_id": "RES-A01"})
		second = self.session("STAFF-A1")
		second.services.residents.get_resident_context(second.identity, "REQ-I-0002", {"resident_id": "RES-A02"})
		self.assertEqual(len(read_database(self.database).audit_events), 2)

	def test_sqlite_audit_fault_returns_no_data(self) -> None:
		session = self.session("STAFF-A1")
		install_fault(self.database, "add_success_audit")
		with self.assertRaises(ContractError) as caught:
			session.services.residents.get_resident_context(session.identity, "REQ-I-0001", {"resident_id": "RES-A01"})
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(read_database(self.database).audit_events, ())

	def test_sqlite_denied_audit_fault_hides_original_code(self) -> None:
		session = self.session("STAFF-A1")
		install_fault(self.database, "record_audit")
		with self.assertRaises(ContractError) as caught:
			session.services.residents.get_resident_context(session.identity, "REQ-I-0001", {"resident_id": "RES-A03"})
		self.assertEqual(caught.exception.to_public_dict()["code"], "DEPENDENCY_UNAVAILABLE")
		self.assertIn("RESOURCE_UNAVAILABLE", caught.exception.internal_detail)


if __name__ == "__main__":
	unittest.main()
