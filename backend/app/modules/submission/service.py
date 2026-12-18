"""Service layer for Module 14: Submission Checklist, ZIP Bundler & Manual Tracking."""

import copy
import csv
import io
import uuid
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.storage.s3_minio_storage import S3MinIOBlobStorage
from app.core.config import Settings
from app.core.exceptions import PolicyViolationError, ResourceNotFoundError
from app.modules.approval.models import ApprovalRequest
from app.modules.commercial.models import CommercialSnapshot
from app.modules.proposal.exporters import export_compliance_matrix_xlsx, export_proposal_docx
from app.modules.proposal.models import ProposalVersion
from app.modules.proposal.service import ProposalService
from app.modules.proposal.validator import escape_spreadsheet_cell
from app.modules.submission.models import SubmissionPackage
from app.modules.submission.packager import (
    DEFAULT_SUBMISSION_CHECKLIST,
    build_submission_zip,
    validate_submission_readiness,
)
from app.modules.submission.schemas import (
    ChecklistUpdateRequest,
    ManualSubmissionRecordRequest,
    SubmissionPackageResponse,
)
from app.modules.tenders.models import Tender
from app.modules.tenders.state_machine import TenderStatus


class SubmissionService:
    """Manages submission checklist, final ZIP export, and manual submission proof."""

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

    async def get_or_init_package(self, tender_id: UUID) -> SubmissionPackage:
        await self._ensure_tender(tender_id)
        pkg = (
            await self._db.execute(
                select(SubmissionPackage)
                .where(SubmissionPackage.tender_id == tender_id)
                .order_by(SubmissionPackage.version_no.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if pkg is None:
            pkg = SubmissionPackage(
                tender_id=tender_id,
                version_no=1,
                checklist_json=copy.deepcopy(DEFAULT_SUBMISSION_CHECKLIST),
            )
            self._db.add(pkg)
            await self._db.flush()
            await self._db.refresh(pkg)
        return pkg

    async def update_checklist(
        self, tender_id: UUID, payload: ChecklistUpdateRequest
    ) -> SubmissionPackage:
        pkg = await self.get_or_init_package(tender_id)
        pkg.checklist_json = [item.model_dump() for item in payload.items]
        await self._db.flush()
        await self._db.refresh(pkg)
        return pkg

    async def build_bundle(self, tender_id: UUID) -> SubmissionPackage:
        tender = await self._ensure_tender(tender_id)
        pkg = await self.get_or_init_package(tender_id)
        validate_submission_readiness(
            tender_status=tender.status,
            checklist=list(pkg.checklist_json or []),
        )

        # Gather approved artifacts
        files: dict[str, bytes] = {}
        prop_svc = ProposalService(self._db)

        compliance_items = await prop_svc.list_compliance_matrix(tender_id)
        if compliance_items:
            files[f"{tender.tender_code}_compliance_matrix.xlsx"] = export_compliance_matrix_xlsx(
                tender_code=tender.tender_code,
                tender_title=tender.title,
                items=compliance_items,
            )

        prop = (
            await self._db.execute(
                select(ProposalVersion)
                .where(ProposalVersion.tender_id == tender_id)
                .order_by(ProposalVersion.version_no.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if prop:
            files[f"{tender.tender_code}_technical_proposal_v{prop.version_no}.docx"] = (
                export_proposal_docx(
                    tender_code=tender.tender_code,
                    client_name=tender.client_name,
                    proposal_title=prop.title,
                    version_no=prop.version_no,
                    sections=[
                        (s.section_title, s.content_md, s.grounding_status)
                        for s in (prop.sections or [])
                    ],
                )
            )

        # Client-facing Commercial Schedule CSV (excludes internal cost & margin %)
        snap = (
            await self._db.execute(
                select(CommercialSnapshot)
                .where(CommercialSnapshot.tender_id == tender_id)
                .order_by(CommercialSnapshot.version_no.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if snap:
            csv_buf = io.StringIO()
            writer = csv.writer(csv_buf)
            writer.writerow(
                [
                    "Tender Code",
                    "Pricing Model",
                    "Currency",
                    "Total Hours",
                    "Net Price",
                    "Tax",
                    "Total Bid Value",
                ]
            )
            writer.writerow(
                [
                    escape_spreadsheet_cell(tender.tender_code),
                    escape_spreadsheet_cell(snap.pricing_model),
                    escape_spreadsheet_cell(snap.currency),
                    str(snap.total_hours),
                    str(snap.net_sell_price),
                    str(snap.tax_amount),
                    str(snap.total_bid_value),
                ]
            )
            files[f"{tender.tender_code}_commercial_schedule_v{snap.version_no}.csv"] = (
                csv_buf.getvalue().encode("utf-8")
            )

        approvals = list(
            (
                await self._db.execute(
                    select(ApprovalRequest).where(ApprovalRequest.tender_id == tender_id)
                )
            )
            .scalars()
            .all()
        )
        approvals_summary = [
            {
                "stage": a.stage,
                "status": a.status,
                "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            }
            for a in approvals
        ]

        next_ver = pkg.version_no + (1 if pkg.bundle_storage_key else 0)
        zip_bytes, manifest = build_submission_zip(
            tender_code=tender.tender_code,
            tender_title=tender.title,
            client_name=tender.client_name,
            version_no=next_ver,
            files=files,
            approvals_summary=approvals_summary,
        )

        pkg_id = uuid.uuid4() if pkg.bundle_storage_key else pkg.id
        key = f"tenders/{tender_id}/packages/{pkg_id}/submission_bundle_v{next_ver}.zip"
        S3MinIOBlobStorage(self._settings).put_object(key, zip_bytes, "application/zip")

        if pkg.bundle_storage_key:
            pkg = SubmissionPackage(
                id=pkg_id,
                tender_id=tender_id,
                version_no=next_ver,
                checklist_json=pkg.checklist_json,
                bundle_storage_key=key,
                manifest_json=manifest,
            )
            self._db.add(pkg)
        else:
            pkg.bundle_storage_key = key
            pkg.manifest_json = manifest

        await self._db.flush()
        await self._db.refresh(pkg)
        return pkg

    async def download_bundle(self, tender_id: UUID, pkg_id: UUID) -> tuple[bytes, str]:
        pkg = (
            await self._db.execute(
                select(SubmissionPackage).where(
                    SubmissionPackage.id == pkg_id, SubmissionPackage.tender_id == tender_id
                )
            )
        ).scalar_one_or_none()
        if not pkg or not pkg.bundle_storage_key:
            raise ResourceNotFoundError("SubmissionPackage", pkg_id)
        data = S3MinIOBlobStorage(self._settings).get_object(pkg.bundle_storage_key)
        return data, f"submission_bundle_v{pkg.version_no}.zip"

    async def record_manual_submission(
        self, tender_id: UUID, payload: ManualSubmissionRecordRequest, user_id: UUID
    ) -> SubmissionPackage:
        tender = await self._ensure_tender(tender_id)
        pkg = await self.get_or_init_package(tender_id)
        if not pkg.bundle_storage_key:
            raise PolicyViolationError(
                code="BUNDLE_NOT_BUILT",
                message="Build the submission package before recording manual submission.",
            )
        pkg.submission_channel = payload.submission_channel.strip()
        pkg.acknowledgement_ref = payload.acknowledgement_ref.strip()
        pkg.submitted_at = payload.submitted_at or datetime.now(UTC)
        pkg.submitted_by = user_id

        if tender.status == TenderStatus.APPROVED.value:
            tender.status = TenderStatus.SUBMITTED.value

        await self._db.flush()
        await self._db.refresh(pkg)
        return pkg

    @staticmethod
    def to_response(pkg: SubmissionPackage) -> SubmissionPackageResponse:
        return SubmissionPackageResponse(
            id=pkg.id,
            tender_id=pkg.tender_id,
            version_no=pkg.version_no,
            checklist_json=list(pkg.checklist_json or []),
            bundle_ready=bool(pkg.bundle_storage_key),
            manifest_json=dict(pkg.manifest_json or {}),
            submitted_at=pkg.submitted_at,
            submitted_by=pkg.submitted_by,
            submission_channel=pkg.submission_channel,
            acknowledgement_ref=pkg.acknowledgement_ref,
            updated_at=pkg.updated_at,
        )
