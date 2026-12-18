"""FastAPI routers for Modules 5, 6, and 9: Requirements, Brief/Risks, and Bid/No-Bid."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.analysis.models import BidAssessment, TenderBrief, TenderRequirement, TenderRisk
from app.modules.analysis.schemas import (
    BidAssessmentResponse,
    BidAssessmentUpsertRequest,
    BidDecisionRequest,
    BidScoreItemResponse,
    RequirementCreateRequest,
    RequirementResponse,
    RequirementUpdateRequest,
    RiskCreateRequest,
    RiskResponse,
    RiskUpdateRequest,
    TenderBriefResponse,
    TenderBriefUpdateRequest,
)
from app.modules.analysis.service import AnalysisService
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.ports.auth import AuthenticatedUser
from app.workers.ai_tasks import extract_requirements_task, generate_brief_and_risks_task

analysis_router = APIRouter(prefix="/tenders/{tender_id}", tags=["Tender Analysis & Bid Gate"])


def _to_req(r: TenderRequirement) -> RequirementResponse:
    return RequirementResponse(
        id=r.id,
        tender_id=r.tender_id,
        req_code=r.req_code,
        category=r.category,
        is_mandatory=r.is_mandatory,
        title=r.title,
        description=r.description,
        source_document_id=r.source_document_id,
        source_page_number=r.source_page_number,
        source_clause_ref=r.source_clause_ref,
        verbatim_excerpt=r.verbatim_excerpt,
        verification_status=r.verification_status,
        eligibility_status=r.eligibility_status,
        needs_revalidation=r.needs_revalidation,
        verified_by=r.verified_by,
        verified_at=r.verified_at,
    )


def _to_risk(r: TenderRisk) -> RiskResponse:
    return RiskResponse(
        id=r.id,
        tender_id=r.tender_id,
        category=r.category,
        title=r.title,
        description=r.description,
        severity=r.severity,
        likelihood=r.likelihood,
        source_document_id=r.source_document_id,
        source_page_number=r.source_page_number,
        mitigation_plan=r.mitigation_plan,
        verification_status=r.verification_status,
        verified_by=r.verified_by,
    )


def _to_bid(a: BidAssessment) -> BidAssessmentResponse:
    return BidAssessmentResponse(
        id=a.id,
        tender_id=a.tender_id,
        version_no=a.version_no,
        weighted_score=a.weighted_score,
        hard_gate_passed=a.hard_gate_passed,
        failed_mandatory_count=a.failed_mandatory_count,
        recommendation=a.recommendation,
        decision=a.decision,
        exception_justification=a.exception_justification,
        decided_by=a.decided_by,
        decided_at=a.decided_at,
        score_items=[
            BidScoreItemResponse(
                criterion_code=i.criterion_code,
                criterion_name=i.criterion_name,
                weight_pct=i.weight_pct,
                raw_score=i.raw_score,
                weighted_value=i.weighted_value,
                rationale=i.rationale,
            )
            for i in (a.score_items or [])
        ],
    )


@analysis_router.post("/requirements/extract", status_code=202)
async def trigger_requirement_extraction(
    tender_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.TECH_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    await AnalysisService(db, settings)._ensure_tender(tender_id)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="REQUIREMENT_EXTRACTION_TRIGGERED",
        entity_type="tender",
        entity_id=str(tender_id),
        tender_id=tender_id,
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    task = extract_requirements_task.delay(str(tender_id), str(current_user.user_id))
    return {"job_id": task.id, "status_url": f"/api/v1/jobs/{task.id}"}


@analysis_router.get("/requirements", response_model=List[RequirementResponse])
async def list_requirements(
    tender_id: UUID,
    category: Optional[str] = None,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[RequirementResponse]:
    rows = await AnalysisService(db, settings).list_requirements(tender_id, category=category)
    return [_to_req(r) for r in rows]


@analysis_router.post("/requirements", response_model=RequirementResponse, status_code=201)
async def create_requirement(
    tender_id: UUID,
    payload: RequirementCreateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.TECH_REVIEWER,
            RoleCode.DELIVERY_PM,
            RoleCode.COMMERCIAL_REVIEWER,
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RequirementResponse:
    req = await AnalysisService(db, settings).create_requirement(
        tender_id, payload, current_user.user_id
    )
    await db.commit()
    return _to_req(req)


@analysis_router.patch("/requirements/{req_id}", response_model=RequirementResponse)
async def update_requirement(
    tender_id: UUID,
    req_id: UUID,
    payload: RequirementUpdateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.TECH_REVIEWER,
            RoleCode.DELIVERY_PM,
            RoleCode.COMMERCIAL_REVIEWER,
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RequirementResponse:
    req = await AnalysisService(db, settings).update_requirement(
        tender_id, req_id, payload, current_user.user_id
    )
    await db.commit()
    return _to_req(req)


@analysis_router.post("/analysis/generate", status_code=202)
async def trigger_brief_and_risks(
    tender_id: UUID,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.TECH_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict:
    await AnalysisService(db, settings)._ensure_tender(tender_id)
    task = generate_brief_and_risks_task.delay(str(tender_id), str(current_user.user_id))
    return {"job_id": task.id, "status_url": f"/api/v1/jobs/{task.id}"}


@analysis_router.get("/brief", response_model=Optional[TenderBriefResponse])
async def get_brief(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Optional[TenderBriefResponse]:
    brief: Optional[TenderBrief] = await AnalysisService(db, settings).get_brief(tender_id)
    if not brief:
        return None
    return TenderBriefResponse(
        id=brief.id,
        tender_id=brief.tender_id,
        executive_summary=brief.executive_summary,
        scope_summary=brief.scope_summary,
        evaluation_criteria=brief.evaluation_criteria,
        submission_instructions=brief.submission_instructions,
        key_dates_json=dict(brief.key_dates_json or {}),
        verification_status=brief.verification_status,
        verified_by=brief.verified_by,
        verified_at=brief.verified_at,
    )


@analysis_router.patch("/brief", response_model=TenderBriefResponse)
async def update_brief(
    tender_id: UUID,
    payload: TenderBriefUpdateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.TECH_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TenderBriefResponse:
    brief = await AnalysisService(db, settings).update_brief(
        tender_id, payload, current_user.user_id
    )
    await db.commit()
    return TenderBriefResponse(
        id=brief.id,
        tender_id=brief.tender_id,
        executive_summary=brief.executive_summary,
        scope_summary=brief.scope_summary,
        evaluation_criteria=brief.evaluation_criteria,
        submission_instructions=brief.submission_instructions,
        key_dates_json=dict(brief.key_dates_json or {}),
        verification_status=brief.verification_status,
        verified_by=brief.verified_by,
        verified_at=brief.verified_at,
    )


@analysis_router.get("/risks", response_model=List[RiskResponse])
async def list_risks(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> List[RiskResponse]:
    rows = await AnalysisService(db, settings).list_risks(tender_id)
    return [_to_risk(r) for r in rows]


@analysis_router.post("/risks", response_model=RiskResponse, status_code=201)
async def create_risk(
    tender_id: UUID,
    payload: RiskCreateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.TECH_REVIEWER,
            RoleCode.DELIVERY_PM,
            RoleCode.COMMERCIAL_REVIEWER,
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RiskResponse:
    risk = await AnalysisService(db, settings).create_risk(tender_id, payload, current_user.user_id)
    await db.commit()
    return _to_risk(risk)


@analysis_router.patch("/risks/{risk_id}", response_model=RiskResponse)
async def update_risk(
    tender_id: UUID,
    risk_id: UUID,
    payload: RiskUpdateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.TECH_REVIEWER,
            RoleCode.DELIVERY_PM,
            RoleCode.COMMERCIAL_REVIEWER,
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RiskResponse:
    risk = await AnalysisService(db, settings).update_risk(
        tender_id, risk_id, payload, current_user.user_id
    )
    await db.commit()
    return _to_risk(risk)


@analysis_router.get("/bid-assessment", response_model=Optional[BidAssessmentResponse])
async def get_bid_assessment(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Optional[BidAssessmentResponse]:
    row = await AnalysisService(db, settings).get_latest_bid_assessment(tender_id)
    return _to_bid(row) if row else None


@analysis_router.put("/bid-assessment", response_model=BidAssessmentResponse)
async def upsert_bid_assessment(
    tender_id: UUID,
    payload: BidAssessmentUpsertRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BidAssessmentResponse:
    assessment = await AnalysisService(db, settings).upsert_bid_assessment(tender_id, payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="BID_ASSESSMENT_SCORED",
        entity_type="bid_assessment",
        entity_id=str(assessment.id),
        tender_id=tender_id,
        after_json={
            "weighted_score": assessment.weighted_score,
            "hard_gate_passed": assessment.hard_gate_passed,
            "recommendation": assessment.recommendation,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return _to_bid(assessment)


@analysis_router.post("/bid-assessment/decide", response_model=BidAssessmentResponse)
async def decide_bid_assessment(
    tender_id: UUID,
    payload: BidDecisionRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.MGMT_APPROVER)
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> BidAssessmentResponse:
    assessment = await AnalysisService(db, settings).decide_bid_assessment(
        tender_id, payload, current_user.user_id
    )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="BID_ASSESSMENT_DECIDED",
        entity_type="bid_assessment",
        entity_id=str(assessment.id),
        tender_id=tender_id,
        after_json={
            "decision": assessment.decision,
            "exception_justification": assessment.exception_justification,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return _to_bid(assessment)
