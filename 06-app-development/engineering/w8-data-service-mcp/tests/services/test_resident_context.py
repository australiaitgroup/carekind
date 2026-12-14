"""getResidentContext：范围内、范围外、不存在、跨机构、family、只返回约定字段、存储和审计故障。"""

import unittest
from dataclasses import fields

from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import ResidentContext
from carekind_w8.ports.records import DataAccessError
from tests.access.support import identity, residents
from tests.contracts.seed import RESIDENTS
from tests.fakes.memory_writing import InMemoryDraftStore
from tests.services.support import audit_rows, build_services, no_business_writes


def read(services: object, principal_id: str, resident_id: str, request_id: str = "REQ-R-0001") -> ResidentContext:
	return services.residents.get_resident_context(identity(principal_id), request_id, {"resident_id": resident_id})


class ResidentContextTest(unittest.TestCase):
	def assert_rejected(self, principal_id: str, resident_id: str, code: ErrorCode) -> dict:
		services = build_services()
		with self.assertRaises(ContractError) as caught:
			read(services, principal_id, resident_id)
		self.assertIs(caught.exception.code, code)
		self.assertEqual(audit_rows(services), [("REQ-R-0001", "denied", code.value, (resident_id,))])
		self.assertTrue(no_business_writes(services))
		return caught.exception.to_public_dict()

	def test_in_scope_returns_only_contract_fields(self) -> None:
		result = read(build_services(), "STAFF-A1", "RES-A02")
		self.assertEqual([item.name for item in fields(result)], ["resident_id", "display_name", "room", "daily_preferences"])
		self.assertEqual(result.resident_id, "RES-A02")
		self.assertFalse(hasattr(result, "organisation_id"))

	def test_unassigned_and_missing_look_identical(self) -> None:
		self.assertEqual(self.assert_rejected("STAFF-A1", "RES-A03", ErrorCode.RESOURCE_UNAVAILABLE),
			self.assert_rejected("STAFF-A1", "RES-A99", ErrorCode.RESOURCE_UNAVAILABLE))

	def test_cross_organisation(self) -> None:
		self.assert_rejected("STAFF-B1", "RES-A01", ErrorCode.RESOURCE_UNAVAILABLE)
		self.assert_rejected("STAFF-A1", "RES-B01", ErrorCode.RESOURCE_UNAVAILABLE)
		self.assertEqual(read(build_services(), "STAFF-B1", "RES-B01").resident_id, "RES-B01")

	def test_family_is_denied_without_revealing_existence(self) -> None:
		self.assertEqual(self.assert_rejected("FAMILY-A01", "RES-A01", ErrorCode.ACCESS_DENIED),
			self.assert_rejected("FAMILY-A01", "RES-A99", ErrorCode.ACCESS_DENIED))

	def test_storage_fault_is_failed_not_unavailable(self) -> None:
		services = build_services(resident_repo=residents(unavailable=True))
		with self.assertRaises(ContractError) as caught:
			read(services, "STAFF-A1", "RES-A01")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertEqual(audit_rows(services), [("REQ-R-0001", "failed", "DEPENDENCY_UNAVAILABLE", ("RES-A01",))])

	def test_audit_failure_returns_no_resident_data(self) -> None:
		services = build_services(store=InMemoryDraftStore(fail_at="record_audit"))
		with self.assertRaises(ContractError) as caught:
			read(services, "STAFF-A1", "RES-A01")
		error = caught.exception
		self.assertIs(error.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIsInstance(error.__cause__, DataAccessError)
		public = str(error.to_public_dict()) + error.internal_detail
		resident = next(item for item in RESIDENTS if item.resident_id == "RES-A01")
		self.assertNotIn(resident.display_name, public)
		self.assertEqual(services.store.audit_events(), ())

	def test_denied_and_audit_failure_keeps_original_code_inside(self) -> None:
		services = build_services(store=InMemoryDraftStore(fail_at="record_audit"))
		with self.assertRaises(ContractError) as caught:
			read(services, "STAFF-A1", "RES-A03")
		self.assertIs(caught.exception.code, ErrorCode.DEPENDENCY_UNAVAILABLE)
		self.assertIn("RESOURCE_UNAVAILABLE", caught.exception.internal_detail)


if __name__ == "__main__":
	unittest.main()
