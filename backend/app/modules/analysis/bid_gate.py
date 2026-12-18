"""Pure-Python Bid/No-Bid weighted scoring and Hard Mandatory Eligibility Gate evaluator."""

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Iterable, List

from app.core.exceptions import PolicyViolationError, ValidationError


class EligibilityStatus(str, Enum):
    PENDING = "PENDING"
    MET = "MET"
    NOT_MET = "NOT_MET"
    WAIVED = "WAIVED"


class BidRecommendation(str, Enum):
    GO = "GO"
    CONDITIONAL = "CONDITIONAL"
    NO_GO = "NO_GO"


class BidDecision(str, Enum):
    PENDING = "PENDING"
    APPROVED_BID = "APPROVED_BID"
    NO_BID = "NO_BID"
    EXCEPTION_APPROVED = "EXCEPTION_APPROVED"


@dataclass(frozen=True)
class CriterionWeightInput:
    code: str
    name: str
    weight_pct: float


@dataclass(frozen=True)
class CriterionScoreInput:
    criterion_code: str
    raw_score: float  # 0..10
    rationale: str = ""


@dataclass(frozen=True)
class ComputedScoreItem:
    criterion_code: str
    criterion_name: str
    weight_pct: float
    raw_score: float
    weighted_value: float
    rationale: str


@dataclass(frozen=True)
class MandatoryRequirementInput:
    req_code: str
    is_mandatory: bool
    verification_status: str
    eligibility_status: str


@dataclass(frozen=True)
class BidEvaluationResult:
    weighted_score: float
    hard_gate_passed: bool
    failed_mandatory_codes: List[str]
    pending_mandatory_codes: List[str]
    recommendation: BidRecommendation
    score_items: List[ComputedScoreItem]


def evaluate_bid_assessment(
    *,
    configured_criteria: List[CriterionWeightInput],
    submitted_scores: List[CriterionScoreInput],
    mandatory_requirements: Iterable[MandatoryRequirementInput],
    min_go_score: float = 65.0,
) -> BidEvaluationResult:
    """Compute weighted Bid/No-Bid score and evaluate hard mandatory eligibility gates."""
    weight_total = round(sum(c.weight_pct for c in configured_criteria), 4)
    if abs(weight_total - 100.0) > 0.01:
        raise ValidationError(f"Configured scoring weights must total 100% (got {weight_total}%).")

    score_map: Dict[str, CriterionScoreInput] = {s.criterion_code: s for s in submitted_scores}
    computed_items: List[ComputedScoreItem] = []
    total_weighted = 0.0

    for crit in configured_criteria:
        submitted = score_map.get(crit.code)
        raw = submitted.raw_score if submitted else 0.0
        if raw < 0.0 or raw > 10.0:
            raise ValidationError(
                f"Criterion '{crit.code}' score must be between 0 and 10 (got {raw})."
            )
        # Weight is % (e.g. 30.0) and raw is 0..10 => weighted contribution = (raw / 10) * weight_pct
        weighted_val = round((raw / 10.0) * crit.weight_pct, 2)
        total_weighted += weighted_val
        computed_items.append(
            ComputedScoreItem(
                criterion_code=crit.code,
                criterion_name=crit.name,
                weight_pct=crit.weight_pct,
                raw_score=raw,
                weighted_value=weighted_val,
                rationale=submitted.rationale if submitted else "",
            )
        )

    total_weighted = round(total_weighted, 2)

    failed_codes: List[str] = []
    pending_codes: List[str] = []
    for req in mandatory_requirements:
        if not req.is_mandatory or req.verification_status == "REJECTED":
            continue
        if req.eligibility_status == EligibilityStatus.NOT_MET.value:
            failed_codes.append(req.req_code)
        elif req.eligibility_status == EligibilityStatus.PENDING.value:
            pending_codes.append(req.req_code)

    hard_gate_passed = len(failed_codes) == 0 and len(pending_codes) == 0

    if failed_codes:
        recommendation = BidRecommendation.NO_GO
    elif not hard_gate_passed:
        recommendation = BidRecommendation.CONDITIONAL
    elif total_weighted >= min_go_score:
        recommendation = BidRecommendation.GO
    else:
        recommendation = BidRecommendation.NO_GO

    return BidEvaluationResult(
        weighted_score=total_weighted,
        hard_gate_passed=hard_gate_passed,
        failed_mandatory_codes=failed_codes,
        pending_mandatory_codes=pending_codes,
        recommendation=recommendation,
        score_items=computed_items,
    )


def verify_proposal_drafting_gate(
    *,
    decision: str,
    hard_gate_passed: bool,
    exception_justification: str,
) -> None:
    """Block transition to PROPOSAL_DRAFTING unless Bid Gate passed or Management Exception logged."""
    if decision == BidDecision.APPROVED_BID.value:
        if not hard_gate_passed:
            raise PolicyViolationError(
                code="HARD_GATE_BLOCKED",
                message=(
                    "Cannot proceed to Proposal Drafting: mandatory eligibility gates failed or "
                    "are still pending."
                ),
            )
        return

    if decision == BidDecision.EXCEPTION_APPROVED.value:
        if not exception_justification.strip():
            raise PolicyViolationError(
                code="EXCEPTION_JUSTIFICATION_REQUIRED",
                message="Management exception approval requires a written justification.",
            )
        return

    raise PolicyViolationError(
        code="BID_GATE_NOT_APPROVED",
        message=(
            f"Bid/No-Bid assessment decision is '{decision}'. Management approval is required "
            "before Proposal Drafting."
        ),
    )
