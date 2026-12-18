import unittest

from app.modules.iam.rbac import (
    Permission,
    RoleCode,
    has_any_role,
    has_permission,
    resolve_permissions,
)


class TestRBACMatrix(unittest.TestCase):
    def test_delivery_pm_rate_blind_isolation(self) -> None:
        roles = [RoleCode.DELIVERY_PM.value]
        self.assertTrue(has_permission(roles, Permission.WBS_EFFORT_WRITE))
        self.assertTrue(has_permission(roles, Permission.APPROVAL_DELIVERY))
        self.assertFalse(has_permission(roles, Permission.RATE_CARDS_READ))
        self.assertFalse(has_permission(roles, Permission.COMMERCIAL_SUMMARY_READ))
        self.assertFalse(has_permission(roles, Permission.COMMERCIAL_DETAIL_READ))
        self.assertFalse(has_permission(roles, Permission.COMMERCIAL_CALCULATE))

    def test_tech_reviewer_no_commercial_or_audit_access(self) -> None:
        roles = [RoleCode.TECH_REVIEWER.value]
        self.assertTrue(has_permission(roles, Permission.REQS_VERIFY_TECH))
        self.assertTrue(has_permission(roles, Permission.APPROVAL_TECH))
        self.assertFalse(has_permission(roles, Permission.RATE_CARDS_READ))
        self.assertFalse(has_permission(roles, Permission.COMMERCIAL_DETAIL_READ))
        self.assertFalse(has_permission(roles, Permission.AUDIT_READ))

    def test_tender_manager_summary_only_not_unit_rates(self) -> None:
        roles = [RoleCode.TENDER_MANAGER.value]
        self.assertTrue(has_permission(roles, Permission.COMMERCIAL_SUMMARY_READ))
        self.assertFalse(has_permission(roles, Permission.RATE_CARDS_READ))
        self.assertFalse(has_permission(roles, Permission.COMMERCIAL_DETAIL_READ))
        self.assertFalse(has_permission(roles, Permission.COMMERCIAL_CALCULATE))

    def test_commercial_reviewer_and_mgmt_approver_separation(self) -> None:
        comm_roles = [RoleCode.COMMERCIAL_REVIEWER.value]
        self.assertTrue(has_permission(comm_roles, Permission.RATE_CARDS_WRITE))
        self.assertTrue(has_permission(comm_roles, Permission.COMMERCIAL_CALCULATE))
        self.assertFalse(has_permission(comm_roles, Permission.APPROVAL_MGMT_FINAL))

        mgmt_roles = [RoleCode.MGMT_APPROVER.value]
        self.assertTrue(has_permission(mgmt_roles, Permission.AUDIT_READ))
        self.assertTrue(has_permission(mgmt_roles, Permission.BID_GATE_APPROVE))
        self.assertTrue(has_permission(mgmt_roles, Permission.APPROVAL_MGMT_FINAL))
        self.assertFalse(has_permission(mgmt_roles, Permission.USERS_MANAGE))

    def test_multi_role_union_and_unknown_role_ignored(self) -> None:
        perms = resolve_permissions(["TECH_REVIEWER", "NON_EXISTENT_ROLE", "DELIVERY_PM"])
        self.assertIn(Permission.APPROVAL_TECH, perms)
        self.assertIn(Permission.WBS_EFFORT_WRITE, perms)
        self.assertTrue(has_any_role(["TECH_REVIEWER"], [RoleCode.ADMIN, RoleCode.TECH_REVIEWER]))
        self.assertFalse(has_any_role(["TECH_REVIEWER"], [RoleCode.ADMIN]))


if __name__ == "__main__":
    unittest.main()
