"""第 08 步：从受控入口的 principal_id 和人员、班次分配资料建立可信身份和 AccessScope。

先用内存资料（规则测试），最后用真实 fixtures JSON 核对同样的结果，并证明它等于第 05 步手写的范围。
"""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from carekind_w8.access.identity import IdentityConfigError, build_trusted_identity
from carekind_w8.adapters.json_fixtures import JsonFixtureStore, JsonPersonnelSource
from carekind_w8.domain.models import Scope, ShiftAssignmentScope
from carekind_w8.ports.records import DataAccessError, ShiftAssignmentRecord
from tests.access.support import ASSIGNMENTS, PRINCIPALS, identity, personnel_facts, with_principal
from tests.adapters.support import copy_real_fixtures, write_json
from tests.contracts.seed import RESIDENTS, STAFF_SCOPES


def resident_scope(principal_id: str) -> list[str]:
	return sorted(identity(principal_id).access_scope.resident_ids())


def moved_assignment(staff_id: str, shift_id: str) -> tuple[ShiftAssignmentRecord, ...]:
	return tuple(replace(item, shift_id=shift_id) if item.staff_id == staff_id else item for item in ASSIGNMENTS)


class StaffScopeTest(unittest.TestCase):
	def test_staff_a1_scope_is_a01_and_a02(self) -> None:
		staff = identity("STAFF-A1")
		self.assertEqual((staff.role, staff.organisation_id), ("staff", "ORG-A"))
		self.assertEqual(staff.access_scope.assignments, (ShiftAssignmentScope("SHIFT-A-AM", ("RES-A01", "RES-A02")),))
		self.assertEqual(staff.principal.scope, Scope("ORG-A", shift_assignments=staff.access_scope.assignments))

	def test_staff_a2_scope_is_a03_only(self) -> None:
		self.assertEqual(resident_scope("STAFF-A2"), ["RES-A03"])

	def test_staff_b1_only_gets_organisation_b(self) -> None:
		staff = identity("STAFF-B1")
		self.assertEqual(staff.organisation_id, "ORG-B")
		self.assertEqual(sorted(staff.access_scope.shift_ids()), ["SHIFT-B-AM"])
		self.assertEqual(resident_scope("STAFF-B1"), ["RES-B01"])

	def test_same_organisation_does_not_mean_assigned(self) -> None:
		a03 = next(resident for resident in RESIDENTS if resident.resident_id == "RES-A03")
		self.assertEqual(a03.organisation_id, identity("STAFF-A1").organisation_id)
		self.assertFalse(identity("STAFF-A1").access_scope.includes_resident(a03))

	def test_computed_scopes_equal_the_scopes_written_by_hand_in_step_05(self) -> None:
		for principal_id, handwritten in STAFF_SCOPES.items():
			with self.subTest(principal=principal_id):
				self.assertEqual(identity(principal_id).access_scope, handwritten)


class FamilyIdentityTest(unittest.TestCase):
	def test_family_has_related_resident_but_no_data_scope(self) -> None:
		family = identity("FAMILY-A01")
		self.assertEqual((family.role, family.organisation_id), ("family", "ORG-A"))
		self.assertEqual(family.principal.scope.related_resident_ids, ("RES-A01",))
		self.assertIsNone(family.access_scope)


class BrokenIdentityDataTest(unittest.TestCase):
	"""数据关联不对或身份不存在：明确失败，不给默认权限，也不算出"一部分"范围。"""

	def assert_refused(self, principal_id: str, message_part: str, **facts: object) -> None:
		with self.assertRaises(IdentityConfigError) as caught:
			build_trusted_identity(principal_id, personnel_facts(**facts))
		self.assertIn(message_part, str(caught.exception))

	def test_unknown_or_malformed_principal_is_refused(self) -> None:
		self.assert_refused("STAFF-Z9", "身份不存在")
		self.assert_refused("", "格式不对")
		self.assert_refused("STAFF A1", "格式不对")

	def assert_shift_refused(self, shift_id: str, message_part: str) -> None:
		# 两份文件一起改成同一个班次，才能单独测到"班次本身不对"，而不是先撞上"多出来的分配"
		self.assert_refused("STAFF-A1", message_part,
			principals=with_principal("STAFF-A1", assigned_shift_ids=(shift_id,)),
			assignments=moved_assignment("STAFF-A1", shift_id))

	def test_assigned_shift_that_does_not_exist(self) -> None:
		self.assert_shift_refused("SHIFT-A-PM", "班次 SHIFT-A-PM 不存在")

	def test_assigned_shift_of_another_organisation(self) -> None:
		self.assert_shift_refused("SHIFT-B-AM", "班次 SHIFT-B-AM 不属于 ORG-A")

	def test_principal_lists_other_shift_but_assignment_stays_on_old_one(self) -> None:
		self.assert_refused("STAFF-A1", "SHIFT-A-AM · assignments：给 STAFF-A1 分配了住户",
			principals=with_principal("STAFF-A1", assigned_shift_ids=("SHIFT-A-PM",)))

	def test_principal_lists_shift_but_shift_has_no_assignment_for_them(self) -> None:
		without_a1 = tuple(item for item in ASSIGNMENTS if item.staff_id != "STAFF-A1")
		self.assert_refused("STAFF-A1", "没有给 STAFF-A1 分配住户", assignments=without_a1)

	def test_shift_assigns_residents_the_principal_does_not_list(self) -> None:
		extra = ASSIGNMENTS + (ShiftAssignmentRecord("SHIFT-B-AM", "STAFF-A1", ("RES-B01",)),)
		self.assert_refused("STAFF-A1", "SHIFT-B-AM", assignments=extra)

	def test_assigned_resident_missing_or_in_another_organisation(self) -> None:
		for resident_id, message in (("RES-A99", "RES-A99 不存在"), ("RES-B01", "RES-B01 不属于 ORG-A")):
			with self.subTest(resident=resident_id):
				changed = tuple(replace(item, resident_ids=("RES-A01", resident_id)) if item.staff_id == "STAFF-A1" else item
					for item in ASSIGNMENTS)
				self.assert_refused("STAFF-A1", message, assignments=changed)

	def test_family_related_resident_in_another_organisation(self) -> None:
		self.assert_refused("FAMILY-A01", "RES-B01 不属于 ORG-A",
			principals=with_principal("FAMILY-A01", related_resident_ids=("RES-B01",)))

	def test_one_broken_record_does_not_block_others(self) -> None:
		broken = with_principal("STAFF-A1", assigned_shift_ids=("SHIFT-A-PM",))
		self.assertEqual(build_trusted_identity("STAFF-A2", personnel_facts(principals=broken)).principal_id, "STAFF-A2")


class RealJsonIdentityTest(unittest.TestCase):
	"""集成：第 06 步的固定快照读真实 fixtures，身份和范围与内存规则测试一致。"""

	def test_identity_from_real_fixtures_matches_memory_seed(self) -> None:
		store = JsonFixtureStore()
		facts = JsonPersonnelSource(store).load_personnel()
		self.assertEqual(facts.source_id, store.load().snapshot_id)
		self.assertEqual(tuple(facts.principals.values()), PRINCIPALS)
		self.assertEqual(facts.shift_assignments, ASSIGNMENTS)
		for record in PRINCIPALS:
			with self.subTest(principal=record.principal_id):
				from_json = build_trusted_identity(record.principal_id, facts)
				from_memory = identity(record.principal_id)
				self.assertEqual((from_json.principal, from_json.access_scope, from_json.display_name),
					(from_memory.principal, from_memory.access_scope, record.display_name))
				self.assertEqual(from_json.source_id, facts.source_id)

	def test_personnel_and_business_data_come_from_one_snapshot(self) -> None:
		store = JsonFixtureStore()
		snapshot = store.load()
		self.assertIn("principals.json", [name for name, _ in snapshot.file_sha256])
		self.assertIs(JsonPersonnelSource(store).load_personnel().shifts, snapshot.shifts)

	def test_broken_personnel_files_fail_when_loading(self) -> None:
		cases = {
			"role admin": lambda data: data[0].update(role="admin"),
			"staff with related_resident_ids": lambda data: data[0].update(related_resident_ids=["RES-A01"]),
			"missing principal_id": lambda data: data[0].pop("principal_id"),
		}
		for name, change in cases.items():
			with self.subTest(case=name), tempfile.TemporaryDirectory() as temporary:
				directory = copy_real_fixtures(Path(temporary))
				principals = json.loads((directory / "principals.json").read_text(encoding="utf-8"))
				change(principals)
				write_json(directory / "principals.json", principals)
				with self.assertRaises(DataAccessError) as caught:
					JsonPersonnelSource(JsonFixtureStore(directory)).load_personnel()
				self.assertIn("principals.json", caught.exception.cause_category)


if __name__ == "__main__":
	unittest.main()
