"""FastAPI router for Module 13: Proposal Review, Approval Gates, and Comments."""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.approval.models import ApprovalRequest, ReviewComment
from app.modules.approval.schemas import (
    ApprovalDecisionRequest,
    ApprovalRequestResponse,
    ApprovalSubmitRequest,
    ReviewCommentCreateRequest,
    ReviewCommentResponse,
)
from app.modules.approval.service import ApprovalService
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.ports.auth import AuthenticatedUser

approval_router = APIRouter(prefix="/tenders/{tender_id}", tags=["Review & Approvals"])


def _to_approval(a: ApprovalRequest) -> ApprovalRequestResponse:
    return ApprovalRequestResponse(
        id=a.id,
        tender_id=a.tender_id,
        stage=a.stage,
        proposal_version_id=a.proposal_version_id,
        commercial_snapshot_id=a.commercial_snapshot_id,
        status=a.status,
        assigned_role=a.assigned_role,
        decided_by=a.decided_by,
        decided_at=a.decided_at,
        comments=a.comments,
        updated_at=a.updated_at,
    )


def _to_comment(c: ReviewComment) -> ReviewCommentResponse:
    return ReviewCommentResponse(
        id=c.id,
        tender_id=c.tender_id,
        target_type=c.target_type,
        target_id=c.target_id,
        author_id=c.author_id,
        body=c.body,
        is_resolved=c.is_resolved,
        created_at=c.created_at,
    )


@approval_router.post("/approvals/submit", response_model=List[ApprovalRequestResponse])
async def submit_for_approval(
    tender_id: UUID,
    payload: ApprovalSubmitRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER)
    ),
    db: AsyncSession = Depends(get_db),
) -> List[ApprovalRequestResponse]:
    rows = await ApprovalService(db).submit_for_approval(tender_id, payload)
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="APPROVAL_CYCLE_SUBMITTED",
        entity_type="tender",
        entity_id=str(tender_id),
        tender_id=tender_id,
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return [_to_approval(r) for r in rows]


@approval_router.get("/approvals", response_model=List[ApprovalRequestResponse])
async def list_approvals(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ApprovalRequestResponse]:
    rows = await ApprovalService(db).list_approvals(tender_id)
    return [_to_approval(r) for r in rows]


@approval_router.post("/approvals/{req_id}/decide", response_model=ApprovalRequestResponse)
async def decide_approval_stage(
    tender_id: UUID,
    req_id: UUID,
    payload: ApprovalDecisionRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApprovalRequestResponse:
    updated = await ApprovalService(db).decide_stage(
        tender_id=tender_id,
        req_id=req_id,
        payload=payload,
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
    )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="APPROVAL_STAGE_DECIDED",
        entity_type="approval_request",
        entity_id=str(updated.id),
        tender_id=tender_id,
        after_json={
            "stage": updated.stage,
            "status": updated.status,
            "comments": updated.comments,
        },
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return _to_approval(updated)


@approval_router.get("/comments", response_model=List[ReviewCommentResponse])
async def list_comments(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[ReviewCommentResponse]:
    rows = await ApprovalService(db).list_comments(tender_id)
    return [_to_comment(c) for c in rows]


@approval_router.post("/comments", response_model=ReviewCommentResponse, status_code=201)
async def add_comment(
    tender_id: UUID,
    payload: ReviewCommentCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewCommentResponse:
    c = await ApprovalService(db).add_comment(tender_id, payload, current_user.user_id)
    await db.commit()
    return _to_comment(c)


@approval_router.patch("/comments/{comment_id}/resolve", response_model=ReviewCommentResponse)
async def resolve_comment(
    tender_id: UUID,
    comment_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ReviewCommentResponse:
    c = await ApprovalService(db).resolve_comment(tender_id, comment_id)
    await db.commit()
    return _to_comment(c)
