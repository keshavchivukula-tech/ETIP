"""Pure-Python multi-role approval stage workflow and prerequisite gate rules."""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Iterable, List

from app.core.exceptions import AuthorizationError, PolicyViolationError, ValidationError


class ApprovalStage(str, Enum):
    TECHNICAL = "TECHNICAL"
    DELIVERY = "DELIVERY"
    COMMERCIAL = "COMMERCIAL"
    MANAGEMENT_FINAL = "MANAGEMENT_FINAL"


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    CHANGES_REQUESTED = "CHANGES_REQUESTED"
    REJECTED = "REJECTED"


STAGE_REQUIRED_ROLES: Dict[ApprovalStage, str] = {
    ApprovalStage.TECHNICAL: "TECH_REVIEWER",
    ApprovalStage.DELIVERY: "DELIVERY_PM",
    ApprovalStage.COMMERCIAL: "COMMERCIAL_REVIEWER",
    ApprovalStage.MANAGEMENT_FINAL: "MGMT_APPROVER",
}

PREREQUISITE_STAGES: List[ApprovalStage] = [
    ApprovalStage.TECHNICAL,
    ApprovalStage.DELIVERY,
    ApprovalStage.COMMERCIAL,
]


@dataclass(frozen=True)
class StageState:
    stage: str
    status: str


def validate_approval_decision(
    *,
    stage: str,
    decision: str,
    comments: str,
    actor_roles: Iterable[str],
    all_stages: Iterable[StageState],
) -> None:
    """Validate actor role authorization and prerequisite approval ordering."""
    stage_enum = ApprovalStage(stage)
    try:
        decision_enum = ApprovalStatus(decision)
    except ValueError as exc:
        raise ValidationError(f"Unsupported approval decision '{decision}'.") from exc

    if decision_enum == ApprovalStatus.PENDING:
        raise ValidationError("Cannot submit decision as PENDING.")

    required_role = STAGE_REQUIRED_ROLES[stage_enum]
    actor_role_set = set(actor_roles)
    if required_role not in actor_role_set and "ADMIN" not in actor_role_set:
        raise AuthorizationError(
            f"Approval stage '{stage_enum.value}' requires role '{required_role}'."
        )

    if decision_enum in {ApprovalStatus.CHANGES_REQUESTED, ApprovalStatus.REJECTED}:
        if not comments.strip():
            raise ValidationError(
                "Comments are required when requesting changes or rejecting an approval stage."
            )

    if stage_enum == ApprovalStage.MANAGEMENT_FINAL and decision_enum == ApprovalStatus.APPROVED:
        status_map = {s.stage: s.status for s in all_stages}
        unapproved = [
            req_stage.value
            for req_stage in PREREQUISITE_STAGES
            if status_map.get(req_stage.value) != ApprovalStatus.APPROVED.value
        ]
        if unapproved:
            raise PolicyViolationError(
                code="PREREQUISITE_APPROVALS_PENDING",
                message=(
                    "Management final approval requires prior sign-off from: "
                    f"{', '.join(unapproved)}."
                ),
                details={"pending_stages": unapproved},
            )
