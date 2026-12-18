"""Pure-Python Tender lifecycle state machine enforcing controlled stage transitions."""

from enum import Enum
from typing import Dict, FrozenSet

from app.core.exceptions import ConflictError


class TenderStatus(str, Enum):
    INTAKE = "INTAKE"
    DOCS_PROCESSED = "DOCS_PROCESSED"
    ANALYSIS_REVIEW = "ANALYSIS_REVIEW"
    BID_ASSESSMENT = "BID_ASSESSMENT"
    NO_BID = "NO_BID"
    PROPOSAL_DRAFTING = "PROPOSAL_DRAFTING"
    COMMERCIAL_PRICING = "COMMERCIAL_PRICING"
    IN_APPROVAL = "IN_APPROVAL"
    APPROVED = "APPROVED"
    SUBMITTED = "SUBMITTED"
    WON = "WON"
    LOST = "LOST"
    CANCELLED = "CANCELLED"


ALLOWED_TRANSITIONS: Dict[TenderStatus, FrozenSet[TenderStatus]] = {
    TenderStatus.INTAKE: frozenset({TenderStatus.DOCS_PROCESSED, TenderStatus.CANCELLED}),
    TenderStatus.DOCS_PROCESSED: frozenset({TenderStatus.ANALYSIS_REVIEW, TenderStatus.CANCELLED}),
    TenderStatus.ANALYSIS_REVIEW: frozenset({TenderStatus.BID_ASSESSMENT, TenderStatus.CANCELLED}),
    TenderStatus.BID_ASSESSMENT: frozenset(
        {TenderStatus.PROPOSAL_DRAFTING, TenderStatus.NO_BID, TenderStatus.CANCELLED}
    ),
    TenderStatus.PROPOSAL_DRAFTING: frozenset(
        {TenderStatus.COMMERCIAL_PRICING, TenderStatus.NO_BID, TenderStatus.CANCELLED}
    ),
    TenderStatus.COMMERCIAL_PRICING: frozenset(
        {TenderStatus.IN_APPROVAL, TenderStatus.PROPOSAL_DRAFTING, TenderStatus.CANCELLED}
    ),
    TenderStatus.IN_APPROVAL: frozenset(
        {
            TenderStatus.APPROVED,
            TenderStatus.PROPOSAL_DRAFTING,
            TenderStatus.COMMERCIAL_PRICING,
            TenderStatus.CANCELLED,
        }
    ),
    TenderStatus.APPROVED: frozenset({TenderStatus.SUBMITTED, TenderStatus.PROPOSAL_DRAFTING}),
    TenderStatus.SUBMITTED: frozenset({TenderStatus.WON, TenderStatus.LOST}),
    TenderStatus.NO_BID: frozenset(),
    TenderStatus.WON: frozenset(),
    TenderStatus.LOST: frozenset(),
    TenderStatus.CANCELLED: frozenset(),
}


def validate_transition(current: TenderStatus, target: TenderStatus) -> None:
    """Raise ConflictError if transitioning from current to target is not permitted."""
    if current == target:
        return
    allowed = ALLOWED_TRANSITIONS.get(current, frozenset())
    if target not in allowed:
        raise ConflictError(
            f"Invalid tender stage transition from '{current.value}' to '{target.value}'.",
            details={
                "current_status": current.value,
                "target_status": target.value,
                "allowed_targets": sorted(s.value for s in allowed),
            },
        )
