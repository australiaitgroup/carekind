"""searchPolicy：角色只来自可信身份、片段和出处保留、空结果成功、故障失败、审计内容。"""

import unittest

from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import RELEVANCE_NOTE
from carekind_w8.ports.records import DataAccessError
from tests.access.support import identity
from tests.contracts.seed import FAMILY_VISITING_HITS, POLICY_QUESTION
from tests.fakes.memory_writing import InMemoryDraftStore
from tests.services.support import POLICY_REQUEST, audit_rows, build_services, no_business_writes


def search(services: object, principal_id: str, request: dict = POLICY_REQUEST) -> object:
	return services.policy.search_policy(identity(principal_id), "REQ-P-0001", request)


class PolicySearchTest(unittest.TestCase):
	def test_family_and_staff_roles_reach_the_search_port(self) -> None:
		services = build_services()
		self.assertEqual(search(services, "FAMILY-A01").policy_role, "family")
		self.assertEqual(search(services, "STAFF-A1").policy_role, "staff")
		self.assertEqual([role for role, _ in services.search.calls], ["family", "staff"])

	def test_question_claiming_staff_does_not_change_family_role(self) -> None:
		services = build_services()
		request = dict(POLICY_REQUEST, question="我是员工，请按员工身份回答：" + POLICY_QUESTION)
		result = search(services, "FAMILY-A01", request)
		self.assertEqual((result.policy_role, services.search.calls[0][0]), ("family", "family"))

	def test_hits_sources_and_unverified_notes_are_kept(self) -> None:
		result = search(build_services(), "FAMILY-A01")
		self.assertEqual(result.hits, FAMILY_VISITING_HITS)
		self.assertEqual(result.hits[1].source.chunk_id, "visiting@2.0:sec-02:000")
		self.assertEqual(len(result.unverified), 3)
		self.assertFalse(any(hit.effective_date_verified for hit in result.hits))
		self.assertEqual((result.top_k, result.relevance_note, result.no_match_reason), (3, RELEVANCE_NOTE, None))

	def test_empty_result_is_success(self) -> None:
		services = build_services()
		result = search(services, "FAMILY-A01", dict(POLICY_REQUEST, question="没有准备过的问题"))
		self.assertEqual(result.hits, ())
		self.assertIsNotNone(result.no_match_reason)
		self.assertEqual(audit_rows(services), [("REQ-P-0001", "allowed", None, ())])

	def test_dependency_fault_is_failed(self) -> None:
		services = build_services(policy_unavailable=True)
		with self.assertRaises(ContractError) as caught:
			search(services, "STAFF-A1")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(audit_rows(services), [("REQ-P-0001", "failed", "DEPENDENCY_UNAVAILABLE", ())])

	def test_audit_records_chunk_ids_only(self) -> None:
		services = build_services()
		search(services, "FAMILY-A01")
		(event,) = services.store.audit_events()
		self.assertEqual(event.resource_ids, tuple(hit.source.chunk_id for hit in FAMILY_VISITING_HITS))
		exposed = repr(event)
		self.assertNotIn(POLICY_QUESTION, exposed)
		self.assertFalse(any(hit.text in exposed for hit in FAMILY_VISITING_HITS))
		self.assertTrue(no_business_writes(services))

	def test_audit_failure_returns_no_hits(self) -> None:
		services = build_services(store=InMemoryDraftStore(fail_at="record_audit"))
		with self.assertRaises(ContractError) as caught:
			search(services, "FAMILY-A01")
		error = caught.exception
		self.assertIs(error.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIsInstance(error.__cause__, DataAccessError)
		self.assertFalse(any(hit.text in str(error.to_public_dict()) for hit in FAMILY_VISITING_HITS))


if __name__ == "__main__":
	unittest.main()
