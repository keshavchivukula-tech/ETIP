"""Service layer for Module 7: Knowledge Repository CRUD, file storage & hybrid search."""

import logging
import uuid
from datetime import date, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.embeddings.providers import OllamaEmbeddingAdapter, OpenAIEmbeddingAdapter
from app.adapters.storage.s3_minio_storage import S3MinIOBlobStorage
from app.adapters.storage.security_upload import safe_unpack_upload
from app.adapters.vector.qdrant_store import QdrantVectorStore
from app.core.config import Settings
from app.core.crypto import SecretCipher
from app.core.exceptions import ResourceNotFoundError
from app.modules.config.models import AIProvider, AITaskRoute
from app.modules.config.schemas import ProviderType, TaskType
from app.modules.knowledge.filters import (
    build_qdrant_knowledge_filter,
    is_item_expired,
    is_item_expiring_soon,
)
from app.modules.knowledge.models import KnowledgeFile, KnowledgeItem, ResourceProfile
from app.modules.knowledge.schemas import (
    KnowledgeFileResponse,
    KnowledgeItemCreateRequest,
    KnowledgeItemResponse,
    KnowledgeItemUpdateRequest,
    KnowledgeSearchHit,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    ResourceProfileCreateRequest,
)
from app.ports.embeddings import EmbeddingProvider

KNOWLEDGE_COLLECTION = "knowledge_chunks"
logger = logging.getLogger(__name__)


class KnowledgeService:
    """Manages structured Knowledge Repository items, files, resources, and hybrid RAG retrieval."""

    def __init__(self, db: AsyncSession, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    @staticmethod
    def to_item_response(item: KnowledgeItem) -> KnowledgeItemResponse:
        return KnowledgeItemResponse(
            id=item.id,
            item_type=item.item_type,
            title=item.title,
            summary=item.summary,
            domain_tags=list(item.domain_tags or []),
            tech_tags=list(item.tech_tags or []),
            metadata_json=dict(item.metadata_json or {}),
            valid_from=item.valid_from,
            valid_until=item.valid_until,
            is_expired=is_item_expired(item.valid_until),
            is_expiring_soon=is_item_expiring_soon(item.valid_until),
            is_referenceable=item.is_referenceable,
            confidentiality_level=item.confidentiality_level,
            status=item.status,
            files=[
                KnowledgeFileResponse(
                    id=f.id,
                    filename=f.filename,
                    mime_type=f.mime_type,
                    file_size_bytes=f.file_size_bytes,
                    sha256_hash=f.sha256_hash,
                    index_status=f.index_status,
                    chunk_count=f.chunk_count,
                    index_error=f.index_error,
                    created_at=f.created_at,
                )
                for f in (item.files or [])
            ],
            updated_at=item.updated_at,
        )

    async def list_items(
        self,
        *,
        item_type: str | None = None,
        status: str | None = "ACTIVE",
        q: str | None = None,
    ) -> list[KnowledgeItem]:
        conditions: list[Any] = []
        if item_type:
            conditions.append(KnowledgeItem.item_type == item_type)
        if status:
            conditions.append(KnowledgeItem.status == status)
        if q:
            like_term = f"%{q.strip()}%"
            conditions.append(
                or_(KnowledgeItem.title.ilike(like_term), KnowledgeItem.summary.ilike(like_term))
            )
        stmt = select(KnowledgeItem)
        if conditions:
            stmt = stmt.where(*conditions)
        stmt = stmt.order_by(KnowledgeItem.updated_at.desc())
        return list((await self._db.execute(stmt)).scalars().all())

    async def get_item(self, item_id: UUID) -> KnowledgeItem:
        row = (
            await self._db.execute(select(KnowledgeItem).where(KnowledgeItem.id == item_id))
        ).scalar_one_or_none()
        if not row:
            raise ResourceNotFoundError("KnowledgeItem", item_id)
        return row

    async def create_item(
        self, payload: KnowledgeItemCreateRequest, user_id: UUID
    ) -> KnowledgeItem:
        item = KnowledgeItem(
            item_type=payload.item_type.value,
            title=payload.title.strip(),
            summary=payload.summary.strip(),
            domain_tags=[t.strip() for t in payload.domain_tags if t.strip()],
            tech_tags=[t.strip() for t in payload.tech_tags if t.strip()],
            metadata_json=payload.metadata_json,
            valid_from=payload.valid_from,
            valid_until=payload.valid_until,
            is_referenceable=payload.is_referenceable,
            confidentiality_level=payload.confidentiality_level,
            status="ACTIVE",
            created_by=user_id,
        )
        self._db.add(item)
        await self._db.flush()
        await self._db.refresh(item)
        return item

    async def update_item(
        self, item_id: UUID, payload: KnowledgeItemUpdateRequest
    ) -> KnowledgeItem:
        item = await self.get_item(item_id)
        if payload.title is not None:
            item.title = payload.title.strip()
        if payload.summary is not None:
            item.summary = payload.summary.strip()
        if payload.domain_tags is not None:
            item.domain_tags = [t.strip() for t in payload.domain_tags if t.strip()]
        if payload.tech_tags is not None:
            item.tech_tags = [t.strip() for t in payload.tech_tags if t.strip()]
        if payload.metadata_json is not None:
            item.metadata_json = payload.metadata_json
        if payload.valid_from is not None:
            item.valid_from = payload.valid_from
        if payload.valid_until is not None:
            item.valid_until = payload.valid_until
        if payload.is_referenceable is not None:
            item.is_referenceable = payload.is_referenceable
        if payload.status is not None:
            item.status = payload.status
        await self._db.flush()
        await self._db.refresh(item)
        return item

    async def attach_file(
        self,
        *,
        item_id: UUID,
        filename: str,
        mime_type: str,
        raw_bytes: bytes,
    ) -> list[KnowledgeFile]:
        await self.get_item(item_id)
        max_bytes = self._settings.MAX_UPLOAD_MB * 1024 * 1024
        unpacked = safe_unpack_upload(filename, raw_bytes, max_bytes=max_bytes)
        storage = S3MinIOBlobStorage(self._settings)

        saved: list[KnowledgeFile] = []
        for entry in unpacked:
            file_id = uuid.uuid4()
            key = f"knowledge/{item_id}/{file_id}_{entry.filename}"
            storage.put_object(key, entry.data, mime_type or "application/octet-stream")
            kfile = KnowledgeFile(
                id=file_id,
                knowledge_item_id=item_id,
                filename=entry.filename,
                mime_type=mime_type or "application/octet-stream",
                file_size_bytes=len(entry.data),
                sha256_hash=entry.sha256_hash,
                storage_key=key,
                index_status="QUEUED",
            )
            self._db.add(kfile)
            saved.append(kfile)
        await self._db.flush()
        return saved

    async def list_expiring_items(self, within_days: int = 60) -> list[KnowledgeItem]:
        cutoff = date.today() + timedelta(days=within_days)
        stmt = (
            select(KnowledgeItem)
            .where(
                KnowledgeItem.status == "ACTIVE",
                KnowledgeItem.valid_until.is_not(None),
                KnowledgeItem.valid_until <= cutoff,
            )
            .order_by(KnowledgeItem.valid_until.asc())
        )
        return list((await self._db.execute(stmt)).scalars().all())

    async def list_resources(self, skill: str | None = None) -> list[ResourceProfile]:
        stmt = select(ResourceProfile).order_by(ResourceProfile.display_name.asc())
        rows = list((await self._db.execute(stmt)).scalars().all())
        if skill:
            needle = skill.lower().strip()
            rows = [r for r in rows if any(needle in s.lower() for s in (r.skills or []))]
        return rows

    async def create_resource(self, payload: ResourceProfileCreateRequest) -> ResourceProfile:
        if payload.cv_knowledge_item_id:
            await self.get_item(payload.cv_knowledge_item_id)
        profile = ResourceProfile(
            display_name=payload.display_name.strip(),
            role_title=payload.role_title.strip(),
            grade_code=payload.grade_code.strip().upper(),
            skills=[s.strip() for s in payload.skills if s.strip()],
            certifications=[c.strip() for c in payload.certifications if c.strip()],
            experience_years=payload.experience_years,
            availability_status=payload.availability_status,
            available_from=payload.available_from,
            cv_knowledge_item_id=payload.cv_knowledge_item_id,
        )
        self._db.add(profile)
        await self._db.flush()
        await self._db.refresh(profile)
        return profile

    async def hybrid_search(self, payload: KnowledgeSearchRequest) -> KnowledgeSearchResponse:
        conditions = [KnowledgeItem.status == "ACTIVE"]
        if payload.item_types:
            conditions.append(KnowledgeItem.item_type.in_([t.value for t in payload.item_types]))
        if not payload.include_expired:
            conditions.append(
                or_(KnowledgeItem.valid_until.is_(None), KnowledgeItem.valid_until >= date.today())
            )
        eligible_items = list(
            (await self._db.execute(select(KnowledgeItem).where(*conditions))).scalars().all()
        )
        if not eligible_items:
            return KnowledgeSearchResponse(mode="HYBRID_VECTOR", hits=[])

        item_map = {str(item.id): item for item in eligible_items}
        embedder, embed_model = await self._resolve_embedding_provider()

        if embedder is not None:
            try:
                query_vec = (await embedder.embed_texts([payload.query], embed_model))[0]
                qdrant = QdrantVectorStore(self._settings.QDRANT_URL, self._settings.QDRANT_API_KEY)
                qfilter = build_qdrant_knowledge_filter(
                    eligible_item_ids=list(item_map.keys()),
                    item_types=[t.value for t in payload.item_types]
                    if payload.item_types
                    else None,
                )
                vector_hits = await qdrant.search(
                    collection=KNOWLEDGE_COLLECTION,
                    query_vector=query_vec,
                    filters=qfilter,
                    limit=payload.limit,
                )
                if vector_hits:
                    hits: list[KnowledgeSearchHit] = []
                    for hit in vector_hits:
                        kid = str(hit.payload.get("knowledge_item_id", ""))
                        item = item_map.get(kid)
                        if not item:
                            continue
                        hits.append(
                            KnowledgeSearchHit(
                                knowledge_item_id=item.id,
                                item_type=item.item_type,
                                title=item.title,
                                chunk_id=hit.point_id,
                                score=round(hit.score, 4),
                                excerpt=str(hit.payload.get("text", ""))[:500],
                                page_number=hit.payload.get("page_number"),
                                section_path=str(hit.payload.get("section_path", "")),
                                valid_until=item.valid_until,
                            )
                        )
                    return KnowledgeSearchResponse(mode="HYBRID_VECTOR", hits=hits)
            except Exception as vec_exc:
                # Fall back to deterministic PG keyword match when vector index is offline
                logger.warning("Qdrant search failed; using keyword fallback: %s", vec_exc)

        terms = [t.lower() for t in payload.query.split() if len(t) > 1]
        scored: list[tuple[float, KnowledgeItem]] = []
        for item in eligible_items:
            haystack = " ".join(
                [item.title, item.summary, *item.domain_tags, *item.tech_tags]
            ).lower()
            matches = sum(1 for t in terms if t in haystack)
            if matches > 0:
                scored.append((round(matches / max(1, len(terms)), 4), item))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return KnowledgeSearchResponse(
            mode="KEYWORD_FALLBACK",
            hits=[
                KnowledgeSearchHit(
                    knowledge_item_id=item.id,
                    item_type=item.item_type,
                    title=item.title,
                    score=score,
                    excerpt=item.summary[:400],
                    valid_until=item.valid_until,
                )
                for score, item in scored[: payload.limit]
            ],
        )

    async def _resolve_embedding_provider(self) -> tuple[EmbeddingProvider | None, str]:
        route = (
            await self._db.execute(
                select(AITaskRoute).where(AITaskRoute.task_type == TaskType.EMBEDDING.value)
            )
        ).scalar_one_or_none()
        if route:
            provider = (
                await self._db.execute(
                    select(AIProvider).where(AIProvider.id == route.primary_provider_id)
                )
            ).scalar_one_or_none()
            if provider and provider.is_active:
                if provider.provider_type == ProviderType.OLLAMA.value:
                    return (
                        OllamaEmbeddingAdapter(
                            base_url=provider.base_url or self._settings.OLLAMA_BASE_URL
                        ),
                        route.primary_model,
                    )
                enc_key = self._settings.APP_ENCRYPTION_KEY or self._settings.JWT_SECRET_KEY
                plain_key = (
                    SecretCipher(enc_key).decrypt(provider.encrypted_api_key)
                    if provider.encrypted_api_key
                    else ""
                )
                return (
                    OpenAIEmbeddingAdapter(
                        api_key=plain_key,
                        base_url=provider.base_url or "https://api.openai.com/v1",
                        is_local=provider.is_local,
                    ),
                    route.primary_model,
                )
        if self._settings.OLLAMA_BASE_URL and self._settings.DEFAULT_EMBEDDING_MODEL:
            return (
                OllamaEmbeddingAdapter(base_url=self._settings.OLLAMA_BASE_URL),
                self._settings.DEFAULT_EMBEDDING_MODEL,
            )
        return None, ""
