"""Service layer for Modules 2, 3, and 4: Tenders, Document Upload, and Page Provenance."""

import base64
import uuid
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.storage.s3_minio_storage import S3MinIOBlobStorage
from app.adapters.storage.security_upload import safe_unpack_upload
from app.core.config import Settings
from app.core.exceptions import ConflictError, ResourceNotFoundError, ValidationError
from app.modules.tenders.models import DocumentBlock, Tender, TenderDocument
from app.modules.tenders.schemas import (
    DocCategory,
    DocumentBlockResponse,
    DocumentPageResponse,
    TenderCreateRequest,
    TenderDocumentResponse,
    TenderResponse,
    TenderUpdateRequest,
)
from app.modules.tenders.state_machine import TenderStatus, validate_transition


class TenderService:
    """Manages tender opportunities, controlled state transitions, and uploaded documents."""

    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    @staticmethod
    def to_doc_response(doc: TenderDocument) -> TenderDocumentResponse:
        return TenderDocumentResponse(
            id=doc.id,
            tender_id=doc.tender_id,
            filename=doc.filename,
            mime_type=doc.mime_type,
            file_size_bytes=doc.file_size_bytes,
            sha256_hash=doc.sha256_hash,
            doc_category=doc.doc_category,
            version_no=doc.version_no,
            parent_doc_id=doc.parent_doc_id,
            parse_status=doc.parse_status,
            page_count=doc.page_count,
            ocr_pages_count=doc.ocr_pages_count,
            parse_error=doc.parse_error,
            created_at=doc.created_at,
        )

    @classmethod
    def to_tender_response(cls, tender: Tender) -> TenderResponse:
        return TenderResponse(
            id=tender.id,
            tender_code=tender.tender_code,
            title=tender.title,
            client_name=tender.client_name,
            client_sector=tender.client_sector,
            solicitation_type=tender.solicitation_type,
            status=tender.status,
            ai_policy=tender.ai_policy,
            submission_deadline=tender.submission_deadline,
            clarification_deadline=tender.clarification_deadline,
            currency=tender.currency,
            pricing_model=tender.pricing_model,
            assigned_tm_id=tender.assigned_tm_id,
            estimated_value_band=tender.estimated_value_band,
            documents=[cls.to_doc_response(d) for d in (tender.documents or [])],
            created_at=tender.created_at,
            updated_at=tender.updated_at,
        )

    async def list_tenders(self, status: Optional[str] = None) -> List[Tender]:
        stmt = select(Tender).order_by(Tender.updated_at.desc())
        if status:
            stmt = stmt.where(Tender.status == status)
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_tender(self, tender_id: UUID) -> Tender:
        row = (
            await self._db.execute(select(Tender).where(Tender.id == tender_id))
        ).scalar_one_or_none()
        if not row:
            raise ResourceNotFoundError("Tender", tender_id)
        return row

    async def create_tender(self, payload: TenderCreateRequest, user_id: UUID) -> Tender:
        existing = (
            await self._db.execute(
                select(Tender).where(Tender.tender_code == payload.tender_code.strip().upper())
            )
        ).scalar_one_or_none()
        if existing:
            raise ConflictError(f"Tender code '{payload.tender_code}' already exists.")

        tender = Tender(
            tender_code=payload.tender_code.strip().upper(),
            title=payload.title.strip(),
            client_name=payload.client_name.strip(),
            client_sector=payload.client_sector.strip(),
            solicitation_type=payload.solicitation_type.value,
            status=TenderStatus.INTAKE.value,
            ai_policy=payload.ai_policy.value,
            submission_deadline=payload.submission_deadline,
            clarification_deadline=payload.clarification_deadline,
            currency=payload.currency.upper(),
            pricing_model=payload.pricing_model.value,
            assigned_tm_id=payload.assigned_tm_id or user_id,
            estimated_value_band=payload.estimated_value_band.strip(),
            created_by=user_id,
        )
        self._db.add(tender)
        await self._db.flush()
        await self._db.refresh(tender)
        return tender

    async def update_tender(self, tender_id: UUID, payload: TenderUpdateRequest) -> Tender:
        tender = await self.get_tender(tender_id)
        if payload.title is not None:
            tender.title = payload.title.strip()
        if payload.client_name is not None:
            tender.client_name = payload.client_name.strip()
        if payload.client_sector is not None:
            tender.client_sector = payload.client_sector.strip()
        if payload.ai_policy is not None:
            tender.ai_policy = payload.ai_policy.value
        if payload.submission_deadline is not None:
            tender.submission_deadline = payload.submission_deadline
        if payload.clarification_deadline is not None:
            tender.clarification_deadline = payload.clarification_deadline
        if payload.currency is not None:
            tender.currency = payload.currency.upper()
        if payload.pricing_model is not None:
            tender.pricing_model = payload.pricing_model.value
        if payload.assigned_tm_id is not None:
            tender.assigned_tm_id = payload.assigned_tm_id
        if payload.estimated_value_band is not None:
            tender.estimated_value_band = payload.estimated_value_band.strip()
        await self._db.flush()
        await self._db.refresh(tender)
        return tender

    async def transition_status(self, tender_id: UUID, target_status: TenderStatus) -> Tender:
        tender = await self.get_tender(tender_id)
        current = TenderStatus(tender.status)
        validate_transition(current, target_status)
        tender.status = target_status.value
        await self._db.flush()
        await self._db.refresh(tender)
        return tender

    async def upload_documents(
        self,
        *,
        tender_id: UUID,
        filename: str,
        mime_type: str,
        raw_bytes: bytes,
        doc_category: DocCategory,
        user_id: UUID,
        parent_doc_id: Optional[UUID] = None,
    ) -> List[TenderDocument]:
        await self.get_tender(tender_id)
        max_bytes = self._settings.MAX_UPLOAD_MB * 1024 * 1024
        entries = safe_unpack_upload(filename, raw_bytes, max_bytes=max_bytes)

        version_no = 1
        if parent_doc_id is not None:
            parent = (
                await self._db.execute(
                    select(TenderDocument).where(
                        TenderDocument.id == parent_doc_id,
                        TenderDocument.tender_id == tender_id,
                    )
                )
            ).scalar_one_or_none()
            if not parent:
                raise ValidationError("Parent document for versioning was not found in this tender.")
            version_no = parent.version_no + 1

        storage = S3MinIOBlobStorage(self._settings)
        saved_docs: List[TenderDocument] = []
        for entry in entries:
            doc_id = uuid.uuid4()
            key = f"tenders/{tender_id}/raw/{doc_id}_{entry.filename}"
            storage.put_object(key, entry.data, mime_type or "application/octet-stream")
            doc = TenderDocument(
                id=doc_id,
                tender_id=tender_id,
                filename=entry.filename,
                mime_type=mime_type or "application/octet-stream",
                file_size_bytes=len(entry.data),
                sha256_hash=entry.sha256_hash,
                storage_key=key,
                doc_category=doc_category.value,
                version_no=version_no,
                parent_doc_id=parent_doc_id,
                parse_status="QUEUED",
                uploaded_by=user_id,
            )
            self._db.add(doc)
            saved_docs.append(doc)
        await self._db.flush()
        return saved_docs

    async def get_document(self, tender_id: UUID, doc_id: UUID) -> TenderDocument:
        doc = (
            await self._db.execute(
                select(TenderDocument).where(
                    TenderDocument.id == doc_id, TenderDocument.tender_id == tender_id
                )
            )
        ).scalar_one_or_none()
        if not doc:
            raise ResourceNotFoundError("TenderDocument", doc_id)
        return doc

    async def get_document_page(
        self, tender_id: UUID, doc_id: UUID, page_number: int, include_image: bool = True
    ) -> DocumentPageResponse:
        doc = await self.get_document(tender_id, doc_id)
        blocks = list(
            (
                await self._db.execute(
                    select(DocumentBlock)
                    .where(
                        and_(
                            DocumentBlock.document_id == doc_id,
                            DocumentBlock.tender_id == tender_id,
                            DocumentBlock.page_number == page_number,
                        )
                    )
                    .order_by(DocumentBlock.block_order.asc())
                )
            )
            .scalars()
            .all()
        )

        image_b64: Optional[str] = None
        if include_image and doc.filename.lower().endswith(".pdf") and page_number >= 1:
            try:
                import fitz

                raw = S3MinIOBlobStorage(self._settings).get_object(doc.storage_key)
                pdf = fitz.open(stream=raw, filetype="pdf")
                if page_number <= len(pdf):
                    pix = pdf[page_number - 1].get_pixmap(dpi=144)
                    image_b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
                pdf.close()
            except Exception:
                image_b64 = None

        return DocumentPageResponse(
            document_id=doc.id,
            filename=doc.filename,
            page_number=page_number,
            total_pages=max(1, doc.page_count),
            blocks=[
                DocumentBlockResponse(
                    id=b.id,
                    page_number=b.page_number,
                    section_path=b.section_path,
                    block_order=b.block_order,
                    block_type=b.block_type,
                    content_text=b.content_text,
                    content_md=b.content_md,
                )
                for b in blocks
            ],
            image_base64=image_b64,
        )
