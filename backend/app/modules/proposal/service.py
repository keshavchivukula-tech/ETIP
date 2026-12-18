"""Service layer for Modules 10 and 11: Compliance Matrix and Technical Proposals."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Set
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.modules.analysis.models import TenderRequirement
from app.modules.knowledge.models import KnowledgeItem
from app.modules.matching.models import CapabilityMatch
from app.modules.proposal.models import ComplianceItem, ProposalSection, ProposalVersion
from app.modules.proposal.schemas import (
    ComplianceItemResponse,
    ComplianceItemUpdateRequest,
    ComplianceStatus,
    ProposalSectionResponse,
    ProposalSectionUpdateRequest,
    ProposalVersionCreateRequest,
    ProposalVersionResponse,
)
from app.modules.proposal.validator import validate_proposal_section_citations
from app.modules.tenders.models import Tender

DEFAULT_PROPOSAL_SECTIONS = [
    "Executive Summary",
    "Understanding of Scope & Objectives",
    "Proposed Technical Architecture & Solution Approach",
    "Delivery Methodology, Governance & SLA Compliance",
    "Relevant Espirit Experience & Certifications",
    "Implementation Roadmap & Risk Mitigation",
]


class ProposalService:
    """Manages Compliance Matrices and Evidence-Grounded Proposal Versions."""

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def get_tender(self, tender_id: UUID) -> Tender:
        tender = (
            await self._db.execute(select(Tender).where(Tender.id == tender_id))
        ).scalar_one_or_none()
        if not tender:
            raise ResourceNotFoundError("Tender", tender_id)
        return tender

    # --- Module 10: Compliance Matrix ---
    async def build_compliance_matrix(self, tender_id: UUID) -> List[ComplianceItemResponse]:
        await self.get_tender(tender_id)
        reqs = list(
            (
                await self._db.execute(
                    select(TenderRequirement).where(
                        TenderRequirement.tender_id == tender_id,
                        TenderRequirement.verification_status != "REJECTED",
                    )
                )
            )
            .scalars()
            .all()
        )
        matches = {
            m.requirement_id: m
            for m in (
                await self._db.execute(
                    select(CapabilityMatch).where(CapabilityMatch.tender_id == tender_id)
                )
            )
            .scalars()
            .all()
        }
        kr_titles = {
            str(k.id): k.title
            for k in (await self._db.execute(select(KnowledgeItem))).scalars().all()
        }
        existing_map = {
            c.requirement_id: c
            for c in (
                await self._db.execute(
                    select(ComplianceItem).where(ComplianceItem.tender_id == tender_id)
                )
            )
            .scalars()
            .all()
        }

        for req in reqs:
            if req.id in existing_map:
                continue
            match = matches.get(req.id)
            if match and match.match_level == "FULL":
                status = ComplianceStatus.COMPLIANT.value
            elif match and match.match_level == "PARTIAL":
                status = ComplianceStatus.PARTIALLY_COMPLIANT.value
            else:
                status = ComplianceStatus.COMPLIANT_WITH_CLARIFICATION.value

            refs: List[Dict[str, Any]] = []
            if match:
                for kid in match.cited_knowledge_item_ids or []:
                    refs.append({"knowledge_item_id": kid, "title": kr_titles.get(kid, kid)})

            self._db.add(
                ComplianceItem(
                    tender_id=tender_id,
                    requirement_id=req.id,
                    compliance_status=status,
                    response_text=match.rationale if match else "",
                    evidence_refs_json=refs,
                )
            )
        await self._db.flush()
        return await self.list_compliance_matrix(tender_id)

    async def list_compliance_matrix(self, tender_id: UUID) -> List[ComplianceItemResponse]:
        await self.get_tender(tender_id)
        stmt = (
            select(ComplianceItem, TenderRequirement)
            .join(TenderRequirement, ComplianceItem.requirement_id == TenderRequirement.id)
            .where(ComplianceItem.tender_id == tender_id)
            .order_by(TenderRequirement.req_code.asc())
        )
        rows = (await self._db.execute(stmt)).all()
        return [
            ComplianceItemResponse(
                id=c.id,
                tender_id=c.tender_id,
                requirement_id=c.requirement_id,
                req_code=r.req_code,
                requirement_title=r.title,
                source_page_number=r.source_page_number,
                source_clause_ref=r.source_clause_ref,
                is_mandatory=r.is_mandatory,
                compliance_status=c.compliance_status,
                response_text=c.response_text,
                evidence_refs_json=list(c.evidence_refs_json or []),
                signed_off_by=c.signed_off_by,
                signed_off_at=c.signed_off_at,
            )
            for c, r in rows
        ]

    async def update_compliance_item(
        self,
        tender_id: UUID,
        item_id: UUID,
        payload: ComplianceItemUpdateRequest,
        user_id: UUID,
    ) -> ComplianceItemResponse:
        row = (
            await self._db.execute(
                select(ComplianceItem, TenderRequirement)
                .join(TenderRequirement, ComplianceItem.requirement_id == TenderRequirement.id)
                .where(ComplianceItem.id == item_id, ComplianceItem.tender_id == tender_id)
            )
        ).first()
        if not row:
            raise ResourceNotFoundError("ComplianceItem", item_id)
        item, req = row

        if payload.compliance_status is not None:
            item.compliance_status = payload.compliance_status.value
        if payload.response_text is not None:
            item.response_text = payload.response_text
        if payload.evidence_refs_json is not None:
            item.evidence_refs_json = payload.evidence_refs_json
        if payload.sign_off:
            item.signed_off_by = user_id
            item.signed_off_at = datetime.now(timezone.utc)
        await self._db.flush()
        await self._db.refresh(item)
        return ComplianceItemResponse(
            id=item.id,
            tender_id=item.tender_id,
            requirement_id=item.requirement_id,
            req_code=req.req_code,
            requirement_title=req.title,
            source_page_number=req.source_page_number,
            source_clause_ref=req.source_clause_ref,
            is_mandatory=req.is_mandatory,
            compliance_status=item.compliance_status,
            response_text=item.response_text,
            evidence_refs_json=list(item.evidence_refs_json or []),
            signed_off_by=item.signed_off_by,
            signed_off_at=item.signed_off_at,
        )

    # --- Module 11: Technical Proposal Generation ---
    async def list_proposals(self, tender_id: UUID) -> List[ProposalVersionResponse]:
        await self.get_tender(tender_id)
        rows = list(
            (
                await self._db.execute(
                    select(ProposalVersion)
                    .where(ProposalVersion.tender_id == tender_id)
                    .order_by(ProposalVersion.version_no.desc())
                )
            )
            .scalars()
            .all()
        )
        return [self._to_proposal_response(v) for v in rows]

    async def get_proposal_version(self, tender_id: UUID, ver_id: UUID) -> ProposalVersion:
        row = (
            await self._db.execute(
                select(ProposalVersion).where(
                    ProposalVersion.id == ver_id, ProposalVersion.tender_id == tender_id
                )
            )
        ).scalar_one_or_none()
        if not row:
            raise ResourceNotFoundError("ProposalVersion", ver_id)
        return row

    async def create_proposal_version(
        self, tender_id: UUID, payload: ProposalVersionCreateRequest, user_id: UUID
    ) -> ProposalVersionResponse:
        await self.get_tender(tender_id)
        max_ver = (
            await self._db.execute(
                select(func.coalesce(func.max(ProposalVersion.version_no), 0)).where(
                    ProposalVersion.tender_id == tender_id
                )
            )
        ).scalar_one()
        version = ProposalVersion(
            tender_id=tender_id,
            version_no=int(max_ver) + 1,
            title=payload.title.strip(),
            template_code=payload.template_code.strip(),
            created_by=user_id,
        )
        self._db.add(version)
        await self._db.flush()

        sections_input = payload.sections or [
            type("Sec", (), {"section_title": title, "content_md": ""})()
            for title in DEFAULT_PROPOSAL_SECTIONS
        ]
        for idx, sec in enumerate(sections_input, start=1):
            self._db.add(
                ProposalSection(
                    proposal_version_id=version.id,
                    section_order=idx,
                    section_title=sec.section_title,
                    content_md=sec.content_md,
                    grounding_status="UNVERIFIED",
                    review_status="DRAFT",
                )
            )
        await self._db.flush()
        await self._db.refresh(version)
        return self._to_proposal_response(version)

    async def update_proposal_section(
        self,
        tender_id: UUID,
        ver_id: UUID,
        sec_id: UUID,
        payload: ProposalSectionUpdateRequest,
        user_id: UUID,
    ) -> ProposalSectionResponse:
        version = await self.get_proposal_version(tender_id, ver_id)
        if version.is_locked:
            raise ConflictError(
                "Approved proposal version is locked. Create a new revision to make changes."
            )

        sec = (
            await self._db.execute(
                select(ProposalSection).where(
                    ProposalSection.id == sec_id, ProposalSection.proposal_version_id == ver_id
                )
            )
        ).scalar_one_or_none()
        if not sec:
            raise ResourceNotFoundError("ProposalSection", sec_id)

        if payload.section_title is not None:
            sec.section_title = payload.section_title.strip()
        if payload.content_md is not None:
            sec.content_md = payload.content_md
            active_kr_ids: Set[str] = {
                str(kid)
                for kid in (
                    await self._db.execute(
                        select(KnowledgeItem.id).where(KnowledgeItem.status == "ACTIVE")
                    )
                )
                .scalars()
                .all()
            }
            check = validate_proposal_section_citations(
                content_md=sec.content_md, allowed_kr_ids=active_kr_ids
            )
            sec.grounding_status = check.grounding_status
            sec.citations_json = [
                {"knowledge_item_id": k} for k in check.valid_kr_ids
            ]

        if payload.mark_reviewed:
            sec.review_status = "REVIEWED"
            sec.reviewed_by = user_id

        await self._db.flush()
        await self._db.refresh(sec)
        return self._to_section_response(sec)

    @staticmethod
    def _to_section_response(s: ProposalSection) -> ProposalSectionResponse:
        return ProposalSectionResponse(
            id=s.id,
            section_order=s.section_order,
            section_title=s.section_title,
            content_md=s.content_md,
            citations_json=list(s.citations_json or []),
            grounding_status=s.grounding_status,
            review_status=s.review_status,
            reviewed_by=s.reviewed_by,
        )

    @classmethod
    def _to_proposal_response(cls, v: ProposalVersion) -> ProposalVersionResponse:
        return ProposalVersionResponse(
            id=v.id,
            tender_id=v.tender_id,
            version_no=v.version_no,
            title=v.title,
            template_code=v.template_code,
            is_locked=v.is_locked,
            locked_at=v.locked_at,
            sections=[cls._to_section_response(s) for s in (v.sections or [])],
            created_at=v.created_at,
        )
