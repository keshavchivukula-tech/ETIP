"""Celery ingestion tasks for Module 4 (Tender Docs) and Module 7 (Knowledge Files)."""

import asyncio
import logging
import uuid
from uuid import UUID

from sqlalchemy import delete, select

from app.adapters.parsers.chunking import chunk_blocks
from app.adapters.parsers.document_parsers import parse_document_bytes
from app.adapters.storage.s3_minio_storage import S3MinIOBlobStorage
from app.adapters.vector.qdrant_store import QdrantVectorStore
from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.modules.knowledge.models import KnowledgeFile, KnowledgeItem
from app.modules.knowledge.service import KNOWLEDGE_COLLECTION, KnowledgeService
from app.modules.tenders.models import DocumentBlock, Tender, TenderDocument
from app.modules.tenders.state_machine import TenderStatus
from app.ports.vector_store import VectorPoint
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

TENDER_COLLECTION = "tender_chunks"


async def _process_tender_document_async(doc_id_str: str) -> dict:
    settings = get_settings()
    doc_id = UUID(doc_id_str)

    async with AsyncSessionLocal() as db:
        doc = (
            await db.execute(select(TenderDocument).where(TenderDocument.id == doc_id))
        ).scalar_one_or_none()
        if not doc:
            return {"status": "missing", "doc_id": doc_id_str}

        doc.parse_status = "PROCESSING"
        doc.parse_error = None
        await db.commit()

        try:
            raw = S3MinIOBlobStorage(settings).get_object(doc.storage_key)
            parsed = parse_document_bytes(raw, doc.filename, doc.mime_type)

            # Replace old blocks idempotently on reprocess
            await db.execute(delete(DocumentBlock).where(DocumentBlock.document_id == doc.id))
            block_rows: list[DocumentBlock] = []
            for blk in parsed.blocks:
                row = DocumentBlock(
                    document_id=doc.id,
                    tender_id=doc.tender_id,
                    page_number=blk.page_number,
                    section_path=blk.section_path[:255],
                    block_order=blk.block_order,
                    block_type=blk.block_type,
                    content_text=blk.content_text,
                    content_md=blk.content_md,
                )
                db.add(row)
                block_rows.append(row)

            # Index chunks in Qdrant if an embedding provider is reachable
            chunks = chunk_blocks(parsed.blocks)
            if chunks:
                embedder, embed_model = await KnowledgeService(
                    db, settings
                )._resolve_embedding_provider()
                if embedder is not None:
                    try:
                        vectors = await embedder.embed_texts([c.text for c in chunks], embed_model)
                        qdrant = QdrantVectorStore(settings.QDRANT_URL, settings.QDRANT_API_KEY)
                        await qdrant.ensure_collection(TENDER_COLLECTION, len(vectors[0]))
                        await qdrant.delete_by_filter(
                            TENDER_COLLECTION, {"document_id": str(doc.id)}
                        )
                        points = [
                            VectorPoint(
                                point_id=str(uuid.uuid4()),
                                vector=vec,
                                payload={
                                    "tender_id": str(doc.tender_id),
                                    "document_id": str(doc.id),
                                    "doc_category": doc.doc_category,
                                    "page_number": chunk.page_number,
                                    "section_path": chunk.section_path,
                                    "chunk_index": chunk.chunk_index,
                                    "text": chunk.text,
                                },
                            )
                            for chunk, vec in zip(chunks, vectors, strict=True)
                        ]
                        await qdrant.upsert(TENDER_COLLECTION, points)
                    except Exception as vec_exc:
                        logger.warning(
                            "Vector indexing skipped/deferred for %s: %s", doc.id, vec_exc
                        )

            doc.parse_status = "COMPLETED"
            doc.page_count = parsed.page_count
            doc.ocr_pages_count = parsed.ocr_pages_count

            tender = (
                await db.execute(select(Tender).where(Tender.id == doc.tender_id))
            ).scalar_one_or_none()
            if tender and tender.status == TenderStatus.INTAKE.value:
                tender.status = TenderStatus.DOCS_PROCESSED.value

            await db.commit()
            return {
                "status": "COMPLETED",
                "doc_id": doc_id_str,
                "pages": parsed.page_count,
                "ocr_pages": parsed.ocr_pages_count,
                "blocks": len(block_rows),
            }
        except Exception as exc:
            doc.parse_status = "FAILED"
            doc.parse_error = str(exc)[:1000]
            await db.commit()
            logger.exception("Failed processing tender document %s", doc_id_str)
            raise


async def _index_knowledge_file_async(file_id_str: str) -> dict:
    settings = get_settings()
    file_id = UUID(file_id_str)

    async with AsyncSessionLocal() as db:
        kfile = (
            await db.execute(select(KnowledgeFile).where(KnowledgeFile.id == file_id))
        ).scalar_one_or_none()
        if not kfile:
            return {"status": "missing", "file_id": file_id_str}

        item = (
            await db.execute(
                select(KnowledgeItem).where(KnowledgeItem.id == kfile.knowledge_item_id)
            )
        ).scalar_one_or_none()
        if not item:
            return {"status": "missing_item", "file_id": file_id_str}

        try:
            raw = S3MinIOBlobStorage(settings).get_object(kfile.storage_key)
            parsed = parse_document_bytes(raw, kfile.filename, kfile.mime_type)
            chunks = chunk_blocks(parsed.blocks)

            if chunks:
                embedder, embed_model = await KnowledgeService(
                    db, settings
                )._resolve_embedding_provider()
                if embedder is not None:
                    vectors = await embedder.embed_texts([c.text for c in chunks], embed_model)
                    qdrant = QdrantVectorStore(settings.QDRANT_URL, settings.QDRANT_API_KEY)
                    await qdrant.ensure_collection(KNOWLEDGE_COLLECTION, len(vectors[0]))
                    await qdrant.delete_by_filter(
                        KNOWLEDGE_COLLECTION, {"knowledge_file_id": str(kfile.id)}
                    )
                    points = [
                        VectorPoint(
                            point_id=str(uuid.uuid4()),
                            vector=vec,
                            payload={
                                "knowledge_item_id": str(item.id),
                                "knowledge_file_id": str(kfile.id),
                                "item_type": item.item_type,
                                "domain_tags": list(item.domain_tags or []),
                                "tech_tags": list(item.tech_tags or []),
                                "page_number": chunk.page_number,
                                "section_path": chunk.section_path,
                                "text": chunk.text,
                            },
                        )
                        for chunk, vec in zip(chunks, vectors, strict=True)
                    ]
                    await qdrant.upsert(KNOWLEDGE_COLLECTION, points)

            kfile.index_status = "INDEXED"
            kfile.chunk_count = len(chunks)
            kfile.index_error = None
            await db.commit()
            return {"status": "INDEXED", "file_id": file_id_str, "chunks": len(chunks)}
        except Exception as exc:
            kfile.index_status = "FAILED"
            kfile.index_error = str(exc)[:1000]
            await db.commit()
            logger.exception("Failed indexing knowledge file %s", file_id_str)
            raise


@celery_app.task(name="app.workers.ingestion.process_tender_document")
def process_tender_document_task(doc_id_str: str) -> dict:
    """Celery task wrapper to parse and index a tender document."""
    return asyncio.run(_process_tender_document_async(doc_id_str))


@celery_app.task(name="app.workers.ingestion.index_knowledge_file")
def index_knowledge_file_task(file_id_str: str) -> dict:
    """Celery task wrapper to parse and index a knowledge repository file."""
    return asyncio.run(_index_knowledge_file_async(file_id_str))
