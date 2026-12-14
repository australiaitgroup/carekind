"""第 09 步最先完成的两个最小场景：A1 读 A01 成功、A1 读 A03 被拒绝。"""

import unittest

from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import ResidentContext
from tests.access.support import identity
from tests.services.support import audit_rows, build_services


class MinimalResidentTest(unittest.TestCase):
	def test_a1_reads_a01(self) -> None:
		services = build_services()
		result = services.residents.get_resident_context(identity("STAFF-A1"), "REQ-0001", {"resident_id": "RES-A01"})
		self.assertEqual(result, ResidentContext("RES-A01", "示例住户 A01", "A-101", ("早餐喜欢配一杯温水", "上午喜欢去活动室听音乐")))
		self.assertEqual(audit_rows(services), [("REQ-0001", "allowed", None, ("RES-A01",))])

	def test_a1_cannot_read_a03(self) -> None:
		services = build_services()
		with self.assertRaises(ContractError) as caught:
			services.residents.get_resident_context(identity("STAFF-A1"), "REQ-0002", {"resident_id": "RES-A03"})
		self.assertIs(caught.exception.code, ErrorCode.RESOURCE_UNAVAILABLE)
		self.assertEqual(audit_rows(services), [("REQ-0002", "denied", "RESOURCE_UNAVAILABLE", ("RES-A03",))])


if __name__ == "__main__":
	unittest.main()
