"""Service layer for Modules 5, 6, and 9: Requirements, Brief/Risks, and Bid/No-Bid Gate."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import PolicyViolationError, ResourceNotFoundError, ValidationError
from app.modules.analysis.bid_gate import (
    BidDecision,
    CriterionScoreInput,
    CriterionWeightInput,
    MandatoryRequirementInput,
    evaluate_bid_assessment,
    verify_proposal_drafting_gate,
)
from app.modules.analysis.models import (
    BidAssessment,
    BidScoreItem,
    TenderBrief,
    TenderRequirement,
    TenderRisk,
)
from app.modules.analysis.schemas import (
    BidAssessmentUpsertRequest,
    BidDecisionRequest,
    RequirementCreateRequest,
    RequirementUpdateRequest,
    RiskCreateRequest,
    RiskUpdateRequest,
    TenderBriefUpdateRequest,
    VerificationStatus,
)
from app.modules.config.service import ConfigService
from app.modules.tenders.models import Tender


class AnalysisService:
    """Manages tender requirements, executive brief, risks, and Bid/No-Bid evaluations."""

    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    async def _ensure_tender(self, tender_id: UUID) -> Tender:
        tender = (
            await self._db.execute(select(Tender).where(Tender.id == tender_id))
        ).scalar_one_or_none()
        if not tender:
            raise ResourceNotFoundError("Tender", tender_id)
        return tender

    # --- Module 5: Requirements ---
    async def list_requirements(
        self, tender_id: UUID, category: str | None = None
    ) -> list[TenderRequirement]:
        await self._ensure_tender(tender_id)
        stmt = (
            select(TenderRequirement)
            .where(TenderRequirement.tender_id == tender_id)
            .order_by(TenderRequirement.req_code.asc())
        )
        if category:
            stmt = stmt.where(TenderRequirement.category == category)
        return list((await self._db.execute(stmt)).scalars().all())

    async def create_requirement(
        self, tender_id: UUID, payload: RequirementCreateRequest, user_id: UUID
    ) -> TenderRequirement:
        await self._ensure_tender(tender_id)
        req_code = payload.req_code
        if not req_code:
            count = (
                await self._db.execute(
                    select(func.count())
                    .select_from(TenderRequirement)
                    .where(TenderRequirement.tender_id == tender_id)
                )
            ).scalar_one()
            req_code = f"REQ-{int(count) + 1:03d}"

        req = TenderRequirement(
            tender_id=tender_id,
            req_code=req_code,
            category=payload.category.value,
            is_mandatory=payload.is_mandatory or payload.category.value == "MANDATORY_ELIGIBILITY",
            title=payload.title.strip(),
            description=payload.description.strip(),
            source_document_id=payload.source_document_id,
            source_page_number=payload.source_page_number,
            source_clause_ref=payload.source_clause_ref.strip(),
            verbatim_excerpt=payload.verbatim_excerpt.strip(),
            verification_status=VerificationStatus.MANUALLY_ADDED.value,
            verified_by=user_id,
            verified_at=datetime.now(UTC),
        )
        self._db.add(req)
        await self._db.flush()
        await self._db.refresh(req)
        return req

    async def update_requirement(
        self,
        tender_id: UUID,
        req_id: UUID,
        payload: RequirementUpdateRequest,
        user_id: UUID,
    ) -> TenderRequirement:
        req = (
            await self._db.execute(
                select(TenderRequirement).where(
                    TenderRequirement.id == req_id, TenderRequirement.tender_id == tender_id
                )
            )
        ).scalar_one_or_none()
        if not req:
            raise ResourceNotFoundError("TenderRequirement", req_id)

        if payload.category is not None:
            req.category = payload.category.value
        if payload.is_mandatory is not None:
            req.is_mandatory = payload.is_mandatory
        if payload.title is not None:
            req.title = payload.title.strip()
        if payload.description is not None:
            req.description = payload.description.strip()
        if payload.source_clause_ref is not None:
            req.source_clause_ref = payload.source_clause_ref.strip()
        if payload.source_page_number is not None:
            req.source_page_number = payload.source_page_number
        if payload.eligibility_status is not None:
            req.eligibility_status = payload.eligibility_status.value
        if payload.needs_revalidation is not None:
            req.needs_revalidation = payload.needs_revalidation
        if payload.verification_status is not None:
            req.verification_status = payload.verification_status.value
            if payload.verification_status in {
                VerificationStatus.VERIFIED,
                VerificationStatus.MODIFIED,
            }:
                req.verified_by = user_id
                req.verified_at = datetime.now(UTC)
                req.needs_revalidation = False

        await self._db.flush()
        await self._db.refresh(req)
        return req

    async def flag_revalidation_for_corrigendum(self, tender_id: UUID) -> int:
        res = await self._db.execute(
            update(TenderRequirement)
            .where(
                TenderRequirement.tender_id == tender_id,
                TenderRequirement.verification_status.in_(
                    ["VERIFIED", "MODIFIED", "MANUALLY_ADDED"]
                ),
            )
            .values(needs_revalidation=True)
        )
        return int(getattr(res, "rowcount", 0) or 0)

    # --- Module 6: Brief & Risks ---
    async def get_brief(self, tender_id: UUID) -> TenderBrief | None:
        await self._ensure_tender(tender_id)
        return (
            await self._db.execute(select(TenderBrief).where(TenderBrief.tender_id == tender_id))
        ).scalar_one_or_none()

    async def update_brief(
        self, tender_id: UUID, payload: TenderBriefUpdateRequest, user_id: UUID
    ) -> TenderBrief:
        brief = await self.get_brief(tender_id)
        if brief is None:
            brief = TenderBrief(tender_id=tender_id)
            self._db.add(brief)
        if payload.executive_summary is not None:
            brief.executive_summary = payload.executive_summary
        if payload.scope_summary is not None:
            brief.scope_summary = payload.scope_summary
        if payload.evaluation_criteria is not None:
            brief.evaluation_criteria = payload.evaluation_criteria
        if payload.submission_instructions is not None:
            brief.submission_instructions = payload.submission_instructions
        if payload.verification_status is not None:
            brief.verification_status = payload.verification_status.value
            if payload.verification_status in {
                VerificationStatus.VERIFIED,
                VerificationStatus.MODIFIED,
            }:
                brief.verified_by = user_id
                brief.verified_at = datetime.now(UTC)
        await self._db.flush()
        await self._db.refresh(brief)
        return brief

    async def list_risks(self, tender_id: UUID) -> list[TenderRisk]:
        await self._ensure_tender(tender_id)
        stmt = (
            select(TenderRisk)
            .where(TenderRisk.tender_id == tender_id)
            .order_by(TenderRisk.created_at.desc())
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def create_risk(
        self, tender_id: UUID, payload: RiskCreateRequest, user_id: UUID
    ) -> TenderRisk:
        await self._ensure_tender(tender_id)
        risk = TenderRisk(
            tender_id=tender_id,
            category=payload.category.upper(),
            title=payload.title.strip(),
            description=payload.description.strip(),
            severity=payload.severity.upper(),
            likelihood=payload.likelihood.upper(),
            source_document_id=payload.source_document_id,
            source_page_number=payload.source_page_number,
            mitigation_plan=payload.mitigation_plan.strip(),
            verification_status=VerificationStatus.MANUALLY_ADDED.value,
            verified_by=user_id,
        )
        self._db.add(risk)
        await self._db.flush()
        await self._db.refresh(risk)
        return risk

    async def update_risk(
        self, tender_id: UUID, risk_id: UUID, payload: RiskUpdateRequest, user_id: UUID
    ) -> TenderRisk:
        risk = (
            await self._db.execute(
                select(TenderRisk).where(
                    TenderRisk.id == risk_id, TenderRisk.tender_id == tender_id
                )
            )
        ).scalar_one_or_none()
        if not risk:
            raise ResourceNotFoundError("TenderRisk", risk_id)
        if payload.title is not None:
            risk.title = payload.title.strip()
        if payload.description is not None:
            risk.description = payload.description.strip()
        if payload.severity is not None:
            risk.severity = payload.severity.upper()
        if payload.likelihood is not None:
            risk.likelihood = payload.likelihood.upper()
        if payload.mitigation_plan is not None:
            risk.mitigation_plan = payload.mitigation_plan.strip()
        if payload.verification_status is not None:
            risk.verification_status = payload.verification_status.value
            if payload.verification_status in {
                VerificationStatus.VERIFIED,
                VerificationStatus.MODIFIED,
            }:
                risk.verified_by = user_id
        await self._db.flush()
        await self._db.refresh(risk)
        return risk

    # --- Module 9: Bid/No-Bid Assessment ---
    async def get_latest_bid_assessment(self, tender_id: UUID) -> BidAssessment | None:
        await self._ensure_tender(tender_id)
        stmt = (
            select(BidAssessment)
            .where(BidAssessment.tender_id == tender_id)
            .order_by(BidAssessment.version_no.desc())
            .limit(1)
        )
        return (await self._db.execute(stmt)).scalar_one_or_none()

    async def upsert_bid_assessment(
        self, tender_id: UUID, payload: BidAssessmentUpsertRequest
    ) -> BidAssessment:
        await self._ensure_tender(tender_id)
        weights_cfg = await ConfigService(self._db, self._settings).get_scoring_weights()
        reqs = await self.list_requirements(tender_id)

        eval_result = evaluate_bid_assessment(
            configured_criteria=[
                CriterionWeightInput(code=c.code, name=c.name, weight_pct=c.weight_pct)
                for c in weights_cfg.criteria
            ],
            submitted_scores=[
                CriterionScoreInput(
                    criterion_code=s.criterion_code, raw_score=s.raw_score, rationale=s.rationale
                )
                for s in payload.scores
            ],
            mandatory_requirements=[
                MandatoryRequirementInput(
                    req_code=r.req_code,
                    is_mandatory=r.is_mandatory,
                    verification_status=r.verification_status,
                    eligibility_status=r.eligibility_status,
                )
                for r in reqs
            ],
            min_go_score=weights_cfg.min_go_score,
        )

        prev = await self.get_latest_bid_assessment(tender_id)
        next_ver = (prev.version_no + 1) if prev else 1
        assessment = BidAssessment(
            tender_id=tender_id,
            version_no=next_ver,
            weighted_score=eval_result.weighted_score,
            hard_gate_passed=eval_result.hard_gate_passed,
            failed_mandatory_count=len(eval_result.failed_mandatory_codes)
            + len(eval_result.pending_mandatory_codes),
            recommendation=eval_result.recommendation.value,
            decision=BidDecision.PENDING.value,
        )
        self._db.add(assessment)
        await self._db.flush()

        for item in eval_result.score_items:
            self._db.add(
                BidScoreItem(
                    assessment_id=assessment.id,
                    criterion_code=item.criterion_code,
                    criterion_name=item.criterion_name,
                    weight_pct=item.weight_pct,
                    raw_score=item.raw_score,
                    weighted_value=item.weighted_value,
                    rationale=item.rationale,
                )
            )
        await self._db.flush()
        await self._db.refresh(assessment)
        return assessment

    async def decide_bid_assessment(
        self, tender_id: UUID, payload: BidDecisionRequest, user_id: UUID
    ) -> BidAssessment:
        assessment = await self.get_latest_bid_assessment(tender_id)
        if assessment is None:
            raise ValidationError("No Bid/No-Bid assessment has been computed for this tender yet.")

        if payload.decision == BidDecision.APPROVED_BID and not assessment.hard_gate_passed:
            raise PolicyViolationError(
                code="HARD_GATE_BLOCKED",
                message=(
                    "Mandatory eligibility gate failed or pending. Use EXCEPTION_APPROVED with a "
                    "written justification or select NO_BID."
                ),
            )
        if (
            payload.decision == BidDecision.EXCEPTION_APPROVED
            and not payload.exception_justification.strip()
        ):
            raise ValidationError("Exception approval requires a non-empty justification.")

        assessment.decision = payload.decision.value
        assessment.exception_justification = payload.exception_justification.strip()
        assessment.decided_by = user_id
        assessment.decided_at = datetime.now(UTC)
        await self._db.flush()
        await self._db.refresh(assessment)
        return assessment

    async def enforce_drafting_gate(self, tender_id: UUID) -> None:
        assessment = await self.get_latest_bid_assessment(tender_id)
        if assessment is None:
            raise PolicyViolationError(
                code="BID_ASSESSMENT_MISSING",
                message=(
                    "A Bid/No-Bid assessment must be completed and approved "
                    "before Proposal Drafting."
                ),
            )
        verify_proposal_drafting_gate(
            decision=assessment.decision,
            hard_gate_passed=assessment.hard_gate_passed,
            exception_justification=assessment.exception_justification,
        )
