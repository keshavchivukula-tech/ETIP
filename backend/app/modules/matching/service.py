"""Service layer for Module 8: Evidence-Grounded Capability Matching."""

from typing import List, Set
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ResourceNotFoundError
from app.modules.analysis.models import TenderRequirement
from app.modules.analysis.schemas import VerificationStatus
from app.modules.knowledge.models import KnowledgeItem
from app.modules.matching.grounding import validate_capability_match_output
from app.modules.matching.models import CapabilityMatch
from app.modules.matching.schemas import CapabilityMatchResponse, CapabilityMatchUpdateRequest
from app.modules.tenders.models import Tender


class MatchingService:
    """Manages requirement-to-Knowledge-Repository capability matches."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def ensure_tender(self, tender_id: UUID) -> Tender:
        tender = (
            await self._db.execute(select(Tender).where(Tender.id == tender_id))
        ).scalar_one_or_none()
        if not tender:
            raise ResourceNotFoundError("Tender", tender_id)
        return tender

    async def list_matches(self, tender_id: UUID) -> List[CapabilityMatchResponse]:
        await self.ensure_tender(tender_id)
        stmt = (
            select(CapabilityMatch, TenderRequirement)
            .join(TenderRequirement, CapabilityMatch.requirement_id == TenderRequirement.id)
            .where(CapabilityMatch.tender_id == tender_id)
            .order_by(TenderRequirement.req_code.asc())
        )
        rows = (await self._db.execute(stmt)).all()
        return [self._to_response(m, req) for m, req in rows]

    async def update_match(
        self,
        tender_id: UUID,
        match_id: UUID,
        payload: CapabilityMatchUpdateRequest,
        user_id: UUID,
    ) -> CapabilityMatchResponse:
        row = (
            await self._db.execute(
                select(CapabilityMatch, TenderRequirement)
                .join(TenderRequirement, CapabilityMatch.requirement_id == TenderRequirement.id)
                .where(CapabilityMatch.id == match_id, CapabilityMatch.tender_id == tender_id)
            )
        ).first()
        if not row:
            raise ResourceNotFoundError("CapabilityMatch", match_id)
        match_obj, req = row

        # Fetch all active KnowledgeItem IDs to prevent citing deleted/non-existent evidence
        active_ids: Set[str] = {
            str(kid)
            for kid in (
                await self._db.execute(
                    select(KnowledgeItem.id).where(KnowledgeItem.status == "ACTIVE")
                )
            )
            .scalars()
            .all()
        }

        proposed_ids: List[str] = []
        if payload.cited_knowledge_item_ids is not None:
            proposed_ids = [str(i) for i in payload.cited_knowledge_item_ids]
        elif payload.primary_knowledge_item_id is not None:
            proposed_ids = [str(payload.primary_knowledge_item_id)]
        else:
            proposed_ids = list(match_obj.cited_knowledge_item_ids or [])

        if (
            payload.primary_knowledge_item_id is not None
            and str(payload.primary_knowledge_item_id) not in proposed_ids
        ):
            proposed_ids.insert(0, str(payload.primary_knowledge_item_id))

        grounded = validate_capability_match_output(
            proposed_match_level=(
                payload.match_level.value if payload.match_level else match_obj.match_level
            ),
            proposed_knowledge_item_ids=proposed_ids,
            proposed_chunk_ids=list(match_obj.cited_chunk_ids or []),
            allowed_knowledge_item_ids=active_ids,
            allowed_chunk_ids=set(match_obj.cited_chunk_ids or []),
            rationale=payload.rationale if payload.rationale is not None else match_obj.rationale,
            gap_description=(
                payload.gap_description
                if payload.gap_description is not None
                else match_obj.gap_description
            ),
        )

        match_obj.match_level = grounded.match_level.value
        match_obj.primary_knowledge_item_id = (
            UUID(grounded.primary_knowledge_item_id) if grounded.primary_knowledge_item_id else None
        )
        match_obj.cited_knowledge_item_ids = grounded.valid_knowledge_item_ids
        match_obj.rationale = grounded.rationale
        match_obj.gap_description = grounded.gap_description
        match_obj.grounding_warnings = grounded.grounding_warnings

        if payload.verification_status is not None:
            match_obj.verification_status = payload.verification_status.value
            if payload.verification_status in {
                VerificationStatus.VERIFIED,
                VerificationStatus.MODIFIED,
            }:
                match_obj.verified_by = user_id

        await self._db.flush()
        await self._db.refresh(match_obj)
        return self._to_response(match_obj, req)

    @staticmethod
    def _to_response(m: CapabilityMatch, req: TenderRequirement) -> CapabilityMatchResponse:
        return CapabilityMatchResponse(
            id=m.id,
            tender_id=m.tender_id,
            requirement_id=m.requirement_id,
            req_code=req.req_code,
            requirement_title=req.title,
            is_mandatory=req.is_mandatory,
            match_level=m.match_level,
            primary_knowledge_item_id=m.primary_knowledge_item_id,
            cited_knowledge_item_ids=list(m.cited_knowledge_item_ids or []),
            cited_chunk_ids=list(m.cited_chunk_ids or []),
            rationale=m.rationale,
            gap_description=m.gap_description,
            grounding_warnings=list(m.grounding_warnings or []),
            verification_status=m.verification_status,
            verified_by=m.verified_by,
        )
