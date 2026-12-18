import unittest

from app.core.exceptions import AuthorizationError, PolicyViolationError, ValidationError
from app.modules.approval.workflow import StageState, validate_approval_decision


class TestApprovalWorkflow(unittest.TestCase):
    def test_wrong_role_blocked(self) -> None:
        with self.assertRaises(AuthorizationError):
            validate_approval_decision(
                stage="COMMERCIAL",
                decision="APPROVED",
                comments="ok",
                actor_roles=["TECH_REVIEWER"],
                all_stages=[],
            )

    def test_changes_requested_requires_comments(self) -> None:
        with self.assertRaises(ValidationError):
            validate_approval_decision(
                stage="TECHNICAL",
                decision="CHANGES_REQUESTED",
                comments="  ",
                actor_roles=["TECH_REVIEWER"],
                all_stages=[],
            )

    def test_management_final_blocked_until_prerequisites_approved(self) -> None:
        stages = [
            StageState("TECHNICAL", "APPROVED"),
            StageState("DELIVERY", "PENDING"),
            StageState("COMMERCIAL", "APPROVED"),
            StageState("MANAGEMENT_FINAL", "PENDING"),
        ]
        with self.assertRaises(PolicyViolationError) as ctx:
            validate_approval_decision(
                stage="MANAGEMENT_FINAL",
                decision="APPROVED",
                comments="Ship it",
                actor_roles=["MGMT_APPROVER"],
                all_stages=stages,
            )
        self.assertEqual(ctx.exception.code, "PREREQUISITE_APPROVALS_PENDING")

    def test_management_final_succeeds_after_all_prerequisites(self) -> None:
        stages = [
            StageState("TECHNICAL", "APPROVED"),
            StageState("DELIVERY", "APPROVED"),
            StageState("COMMERCIAL", "APPROVED"),
            StageState("MANAGEMENT_FINAL", "PENDING"),
        ]
        validate_approval_decision(
            stage="MANAGEMENT_FINAL",
            decision="APPROVED",
            comments="Approved for submission",
            actor_roles=["MGMT_APPROVER"],
            all_stages=stages,
        )


if __name__ == "__main__":
    unittest.main()
