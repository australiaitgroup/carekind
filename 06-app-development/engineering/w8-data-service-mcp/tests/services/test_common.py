"""三个 service 共同的要求：输入在审计边界内校验、身份字段被拒绝、每次调用恰好一条审计、不写业务数据、响应格式。"""

import unittest

from carekind_w8.domain.errors import ContractError, ErrorCode
from carekind_w8.domain.models import IDENTITY_FIELDS
from carekind_w8.services.responses import respond
from tests.access.support import CLOCK, identity
from tests.services.support import POLICY_REQUEST, audit_rows, build_services, no_business_writes

VALID_REQUESTS: dict[str, dict[str, object]] = {
	"residents": {"resident_id": "RES-A01"},
	"tasks": {"shift_id": "SHIFT-A-AM"},
	"policy": POLICY_REQUEST,
}
BAD_REQUESTS: tuple[object, ...] = (None, "RES-A01", {}, {"resident_id": ""}, {"shift_id": 7},
	{"question": "", "as_of": "2026-12-07", "top_k": 3}, {"unknown": "x"})


def call(services: object, kind: str, principal_id: str, request: object, request_id: str = "REQ-C-0001") -> object:
	methods = {"residents": services.residents.get_resident_context, "tasks": services.tasks.get_shift_tasks,
		"policy": services.policy.search_policy}
	return methods[kind](identity(principal_id), request_id, request)


class InputInsideAuditBoundaryTest(unittest.TestCase):
	def test_malformed_requests_are_denied_and_audited(self) -> None:
		for kind in VALID_REQUESTS:
			for request in BAD_REQUESTS:
				with self.subTest(kind=kind, request=request):
					services = build_services()
					with self.assertRaises(ContractError) as caught:
						call(services, kind, "STAFF-A1", request)
					self.assertIs(caught.exception.code, ErrorCode.INVALID_ARGUMENT)
					self.assertEqual(audit_rows(services), [("REQ-C-0001", "denied", "INVALID_ARGUMENT", ())])

	def test_identity_fields_in_request_are_rejected(self) -> None:
		for kind, valid in VALID_REQUESTS.items():
			for field in ("principal_id", "role", "organisation_id", "scope"):
				with self.subTest(kind=kind, field=field):
					services = build_services()
					with self.assertRaises(ContractError) as caught:
						call(services, kind, "STAFF-A1", dict(valid, **{field: "STAFF-A2"}))
					self.assertEqual((caught.exception.code, caught.exception.field), (ErrorCode.INVALID_ARGUMENT, field))
					self.assertEqual(audit_rows(services)[0][1:], ("denied", "INVALID_ARGUMENT", ()))
		self.assertTrue({"principal_id", "role", "organisation_id", "scope"} <= IDENTITY_FIELDS)

	def test_malformed_input_does_not_echo_values(self) -> None:
		secret = "SECRET-VALUE-<script>"
		services = build_services()
		with self.assertRaises(ContractError) as caught:
			call(services, "residents", "STAFF-A1", {"resident_id": secret})
		self.assertNotIn(secret, str(caught.exception.to_public_dict()))


class AuditPerCallTest(unittest.TestCase):
	def test_exactly_one_row_per_call_with_clock_time(self) -> None:
		services = build_services()
		call(services, "residents", "STAFF-A1", {"resident_id": "RES-A01"}, "REQ-C-0001")
		with self.assertRaises(ContractError):
			call(services, "residents", "STAFF-A1", {"resident_id": "RES-A03"}, "REQ-C-0002")
		with self.assertRaises(ContractError):
			call(services, "tasks", "FAMILY-A01", {"shift_id": "SHIFT-A-AM"}, "REQ-C-0003")
		call(services, "policy", "FAMILY-A01", POLICY_REQUEST, "REQ-C-0004")
		events = services.store.audit_events()
		self.assertEqual([event.request_id for event in events], [f"REQ-C-{n:04d}" for n in range(1, 5)])
		self.assertEqual([event.outcome for event in events], ["allowed", "denied", "denied", "allowed"])
		self.assertTrue(all(event.occurred_at == CLOCK.now() for event in events))
		self.assertEqual({event.use_case for event in events}, {"getResidentContext", "getShiftTasks", "searchPolicy"})
		self.assertTrue(no_business_writes(services))


class ResponseEnvelopeTest(unittest.TestCase):
	def test_success_and_error_envelopes(self) -> None:
		services = build_services()
		ok = respond("REQ-C-0001", lambda: call(services, "residents", "STAFF-A1", {"resident_id": "RES-A01"}, "REQ-C-0001"))
		self.assertEqual((ok["request_id"], ok["ok"], ok["result"]["resident_id"]), ("REQ-C-0001", True, "RES-A01"))
		bad = respond("REQ-C-0002", lambda: call(services, "residents", "STAFF-A1", {"resident_id": "RES-A03"}, "REQ-C-0002"))
		self.assertEqual((bad["ok"], bad["error"]["code"]), (False, "RESOURCE_UNAVAILABLE"))
		self.assertNotIn("result", bad)
		self.assertNotIn("internal_detail", str(bad))

	def test_programming_errors_are_not_disguised(self) -> None:
		def broken() -> object:
			raise RuntimeError("bug")
		with self.assertRaises(RuntimeError):
			respond("REQ-C-0003", broken)


if __name__ == "__main__":
	unittest.main()
