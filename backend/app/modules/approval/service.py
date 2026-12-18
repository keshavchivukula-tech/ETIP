"""Service layer for Module 13: Multi-Role Approval Workflow and Version Locking."""

from datetime import datetime, timezone
from typing import List
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundError
from app.modules.approval.models import ApprovalRequest, ReviewComment
from app.modules.approval.schemas import (
    ApprovalDecisionRequest,
    ApprovalSubmitRequest,
    ReviewCommentCreateRequest,
)
from app.modules.approval.workflow import (
    STAGE_REQUIRED_ROLES,
    ApprovalStage,
    ApprovalStatus,
    StageState,
    validate_approval_decision,
)
from app.modules.commercial.models import CommercialSnapshot
from app.modules.proposal.models import ProposalVersion
from app.modules.tenders.models import Tender
from app.modules.tenders.state_machine import TenderStatus


class ApprovalService:
    """Orchestrates multi-stage proposal reviews, comments, and final approval lock."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def _ensure_tender(self, tender_id: UUID) -> Tender:
        tender = (
            await self._db.execute(select(Tender).where(Tender.id == tender_id))
        ).scalar_one_or_none()
        if not tender:
            raise ResourceNotFoundError("Tender", tender_id)
        return tender

    async def submit_for_approval(
        self, tender_id: UUID, payload: ApprovalSubmitRequest
    ) -> List[ApprovalRequest]:
        tender = await self._ensure_tender(tender_id)

        prop_ver_id = payload.proposal_version_id
        if prop_ver_id is None:
            latest_prop = (
                await self._db.execute(
                    select(ProposalVersion)
                    .where(ProposalVersion.tender_id == tender_id)
                    .order_by(ProposalVersion.version_no.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            prop_ver_id = latest_prop.id if latest_prop else None

        comm_snap_id = payload.commercial_snapshot_id
        if comm_snap_id is None:
            latest_snap = (
                await self._db.execute(
                    select(CommercialSnapshot)
                    .where(CommercialSnapshot.tender_id == tender_id)
                    .order_by(CommercialSnapshot.version_no.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            comm_snap_id = latest_snap.id if latest_snap else None

        await self._db.execute(
            delete(ApprovalRequest).where(ApprovalRequest.tender_id == tender_id)
        )

        created: List[ApprovalRequest] = []
        for stage in ApprovalStage:
            req = ApprovalRequest(
                tender_id=tender_id,
                stage=stage.value,
                proposal_version_id=prop_ver_id,
                commercial_snapshot_id=comm_snap_id,
                status=ApprovalStatus.PENDING.value,
                assigned_role=STAGE_REQUIRED_ROLES[stage],
            )
            self._db.add(req)
            created.append(req)

        if tender.status in {
            TenderStatus.PROPOSAL_DRAFTING.value,
            TenderStatus.COMMERCIAL_PRICING.value,
        }:
            tender.status = TenderStatus.IN_APPROVAL.value

        await self._db.flush()
        return await self.list_approvals(tender_id)

    async def list_approvals(self, tender_id: UUID) -> List[ApprovalRequest]:
        await self._ensure_tender(tender_id)
        return list(
            (
                await self._db.execute(
                    select(ApprovalRequest).where(ApprovalRequest.tender_id == tender_id)
                )
            )
            .scalars()
            .all()
        )

    async def decide_stage(
        self,
        *,
        tender_id: UUID,
        req_id: UUID,
        payload: ApprovalDecisionRequest,
        actor_user_id: UUID,
        actor_roles: List[str],
    ) -> ApprovalRequest:
        tender = await self._ensure_tender(tender_id)
        all_reqs = await self.list_approvals(tender_id)
        target = next((r for r in all_reqs if r.id == req_id), None)
        if not target:
            raise ResourceNotFoundError("ApprovalRequest", req_id)

        validate_approval_decision(
            stage=target.stage,
            decision=payload.decision.value,
            comments=payload.comments,
            actor_roles=actor_roles,
            all_stages=[StageState(stage=r.stage, status=r.status) for r in all_reqs],
        )

        target.status = payload.decision.value
        target.comments = payload.comments.strip()
        target.decided_by = actor_user_id
        target.decided_at = datetime.now(timezone.utc)

        if payload.decision == ApprovalStatus.CHANGES_REQUESTED:
            tender.status = TenderStatus.PROPOSAL_DRAFTING.value
        elif (
            target.stage == ApprovalStage.MANAGEMENT_FINAL.value
            and payload.decision == ApprovalStatus.APPROVED
        ):
            now = datetime.now(timezone.utc)
            if target.proposal_version_id:
                prop = (
                    await self._db.execute(
                        select(ProposalVersion).where(
                            ProposalVersion.id == target.proposal_version_id
                        )
                    )
                ).scalar_one_or_none()
                if prop:
                    prop.is_locked = True
                    prop.locked_at = now
                    prop.locked_by = actor_user_id
            if target.commercial_snapshot_id:
                snap = (
                    await self._db.execute(
                        select(CommercialSnapshot).where(
                            CommercialSnapshot.id == target.commercial_snapshot_id
                        )
                    )
                ).scalar_one_or_none()
                if snap:
                    snap.is_locked = True
            tender.status = TenderStatus.APPROVED.value

        await self._db.flush()
        await self._db.refresh(target)
        return target

    async def list_comments(self, tender_id: UUID) -> List[ReviewComment]:
        await self._ensure_tender(tender_id)
        return list(
            (
                await self._db.execute(
                    select(ReviewComment)
                    .where(ReviewComment.tender_id == tender_id)
                    .order_by(ReviewComment.created_at.desc())
                )
            )
            .scalars()
            .all()
        )

    async def add_comment(
        self, tender_id: UUID, payload: ReviewCommentCreateRequest, user_id: UUID
    ) -> ReviewComment:
        await self._ensure_tender(tender_id)
        comment = ReviewComment(
            tender_id=tender_id,
            target_type=payload.target_type.upper(),
            target_id=payload.target_id,
            author_id=user_id,
            body=payload.body.strip(),
        )
        self._db.add(comment)
        await self._db.flush()
        await self._db.refresh(comment)
        return comment

    async def resolve_comment(self, tender_id: UUID, comment_id: UUID) -> ReviewComment:
        comment = (
            await self._db.execute(
                select(ReviewComment).where(
                    ReviewComment.id == comment_id, ReviewComment.tender_id == tender_id
                )
            )
        ).scalar_one_or_none()
        if not comment:
            raise ResourceNotFoundError("ReviewComment", comment_id)
        comment.is_resolved = True
        await self._db.flush()
        await self._db.refresh(comment)
        return comment
