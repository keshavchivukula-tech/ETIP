"""Qdrant implementation of VectorStore port with filtered search."""

from typing import Any, Dict, List, Optional

from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models as qmodels

from app.ports.vector_store import VectorPoint, VectorSearchHit


class QdrantVectorStore:
    """Manages Qdrant collections, upserts, and metadata-filtered vector searches."""

    def __init__(self, url: str, api_key: str = "") -> None:
        self._client = AsyncQdrantClient(url=url, api_key=api_key or None)

    async def ensure_collection(self, name: str, dimension: int) -> None:
        exists = await self._client.collection_exists(name)
        if not exists:
            await self._client.create_collection(
                collection_name=name,
                vectors_config=qmodels.VectorParams(
                    size=dimension,
                    distance=qmodels.Distance.COSINE,
                ),
            )

    async def upsert(self, collection: str, points: List[VectorPoint]) -> None:
        if not points:
            return
        qpoints = [
            qmodels.PointStruct(id=p.point_id, vector=p.vector, payload=p.payload)
            for p in points
        ]
        await self._client.upsert(collection_name=collection, points=qpoints, wait=True)

    async def search(
        self,
        collection: str,
        query_vector: List[float],
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 10,
    ) -> List[VectorSearchHit]:
        exists = await self._client.collection_exists(collection)
        if not exists:
            return []

        qfilter = self._build_filter(filters) if filters else None
        results = await self._client.search(
            collection_name=collection,
            query_vector=query_vector,
            query_filter=qfilter,
            limit=limit,
            with_payload=True,
        )
        return [
            VectorSearchHit(
                point_id=str(hit.id),
                score=float(hit.score),
                payload=dict(hit.payload or {}),
            )
            for hit in results
        ]

    async def delete_by_filter(self, collection: str, filters: Dict[str, Any]) -> None:
        exists = await self._client.collection_exists(collection)
        if not exists:
            return
        qfilter = self._build_filter(filters)
        if qfilter is not None:
            await self._client.delete(
                collection_name=collection,
                points_selector=qmodels.FilterSelector(filter=qfilter),
                wait=True,
            )

    @staticmethod
    def _build_filter(filters: Dict[str, Any]) -> Optional[qmodels.Filter]:
        must: List[qmodels.Condition] = []
        for key, value in filters.items():
            if value is None:
                continue
            if isinstance(value, list):
                if len(value) == 0:
                    continue
                must.append(qmodels.FieldCondition(key=key, match=qmodels.MatchAny(any=value)))
            else:
                must.append(qmodels.FieldCondition(key=key, match=qmodels.MatchValue(value=value)))
        return qmodels.Filter(must=must) if must else None
