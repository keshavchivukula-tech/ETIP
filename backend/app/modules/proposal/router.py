"""FastAPI routers for Modules 10 and 11: Compliance Matrix & Technical Proposals."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError
from app.db.session import get_db
from app.modules.audit.service import AuditService
from app.modules.iam.dependencies import get_current_user, require_roles
from app.modules.iam.rbac import RoleCode
from app.modules.proposal.exporters import export_compliance_matrix_xlsx, export_proposal_docx
from app.modules.proposal.schemas import (
    ComplianceItemResponse,
    ComplianceItemUpdateRequest,
    ProposalSectionResponse,
    ProposalSectionUpdateRequest,
    ProposalVersionCreateRequest,
    ProposalVersionResponse,
)
from app.modules.proposal.service import ProposalService
from app.ports.auth import AuthenticatedUser
from app.workers.ai_tasks import draft_proposal_section_task

proposal_router = APIRouter(prefix="/tenders/{tender_id}", tags=["Compliance & Proposal"])


@proposal_router.post("/compliance-matrix/build", response_model=list[ComplianceItemResponse])
async def build_compliance_matrix(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.TECH_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[ComplianceItemResponse]:
    items = await ProposalService(db).build_compliance_matrix(tender_id)
    await db.commit()
    return items


@proposal_router.get("/compliance-matrix", response_model=list[ComplianceItemResponse])
async def list_compliance_matrix(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ComplianceItemResponse]:
    return await ProposalService(db).list_compliance_matrix(tender_id)


@proposal_router.patch("/compliance-matrix/{item_id}", response_model=ComplianceItemResponse)
async def update_compliance_item(
    tender_id: UUID,
    item_id: UUID,
    payload: ComplianceItemUpdateRequest,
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
) -> ComplianceItemResponse:
    updated = await ProposalService(db).update_compliance_item(
        tender_id, item_id, payload, current_user.user_id
    )
    await db.commit()
    return updated


@proposal_router.get("/compliance-matrix/export")
async def export_compliance_matrix(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    svc = ProposalService(db)
    tender = await svc.get_tender(tender_id)
    items = await svc.list_compliance_matrix(tender_id)
    xlsx_bytes = export_compliance_matrix_xlsx(
        tender_code=tender.tender_code,
        tender_title=tender.title,
        items=items,
    )
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{tender.tender_code}_compliance_matrix.xlsx"'
            )
        },
    )


@proposal_router.get("/proposals", response_model=list[ProposalVersionResponse])
async def list_proposals(
    tender_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ProposalVersionResponse]:
    return await ProposalService(db).list_proposals(tender_id)


@proposal_router.post("/proposals", response_model=ProposalVersionResponse, status_code=201)
async def create_proposal(
    tender_id: UUID,
    payload: ProposalVersionCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(
        require_roles(RoleCode.ADMIN, RoleCode.TENDER_MANAGER, RoleCode.TECH_REVIEWER)
    ),
    db: AsyncSession = Depends(get_db),
) -> ProposalVersionResponse:
    created = await ProposalService(db).create_proposal_version(
        tender_id, payload, current_user.user_id
    )
    await AuditService(db).record(
        actor_user_id=current_user.user_id,
        actor_roles=current_user.roles,
        action="PROPOSAL_VERSION_CREATED",
        entity_type="proposal_version",
        entity_id=str(created.id),
        tender_id=tender_id,
        after_json={"version_no": created.version_no, "title": created.title},
        ip_address=request.client.host if request.client else "unknown",
    )
    await db.commit()
    return created


@proposal_router.post("/proposals/{ver_id}/sections/{sec_id}/draft", status_code=202)
async def draft_proposal_section(
    tender_id: UUID,
    ver_id: UUID,
    sec_id: UUID,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.TECH_REVIEWER,
            RoleCode.DELIVERY_PM,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> dict:
    version = await ProposalService(db).get_proposal_version(tender_id, ver_id)
    if version.is_locked:
        raise ConflictError("Approved proposal version is locked.")
    task = draft_proposal_section_task.delay(
        str(tender_id), str(ver_id), str(sec_id), str(current_user.user_id)
    )
    return {"job_id": task.id, "status_url": f"/api/v1/jobs/{task.id}"}


@proposal_router.patch(
    "/proposals/{ver_id}/sections/{sec_id}", response_model=ProposalSectionResponse
)
async def update_proposal_section(
    tender_id: UUID,
    ver_id: UUID,
    sec_id: UUID,
    payload: ProposalSectionUpdateRequest,
    current_user: AuthenticatedUser = Depends(
        require_roles(
            RoleCode.ADMIN,
            RoleCode.TENDER_MANAGER,
            RoleCode.TECH_REVIEWER,
            RoleCode.DELIVERY_PM,
        )
    ),
    db: AsyncSession = Depends(get_db),
) -> ProposalSectionResponse:
    updated = await ProposalService(db).update_proposal_section(
        tender_id, ver_id, sec_id, payload, current_user.user_id
    )
    await db.commit()
    return updated


@proposal_router.get("/proposals/{ver_id}/export-docx")
async def export_proposal_word(
    tender_id: UUID,
    ver_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    svc = ProposalService(db)
    tender = await svc.get_tender(tender_id)
    version = await svc.get_proposal_version(tender_id, ver_id)
    docx_bytes = export_proposal_docx(
        tender_code=tender.tender_code,
        client_name=tender.client_name,
        proposal_title=version.title,
        version_no=version.version_no,
        sections=[
            (s.section_title, s.content_md, s.grounding_status) for s in (version.sections or [])
        ],
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{tender.tender_code}_proposal_v{version.version_no}.docx"'
            )
        },
    )
