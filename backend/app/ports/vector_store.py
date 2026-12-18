"""Vector database port definitions."""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class VectorPoint:
    point_id: str
    vector: list[float]
    payload: dict[str, Any]


@dataclass(frozen=True)
class VectorSearchHit:
    point_id: str
    score: float
    payload: dict[str, Any]


class VectorStore(Protocol):
    """Port implemented by Qdrant or alternative vector store adapters."""

    async def ensure_collection(self, name: str, dimension: int) -> None: ...

    async def upsert(self, collection: str, points: list[VectorPoint]) -> None: ...

    async def search(
        self,
        collection: str,
        query_vector: list[float],
        filters: dict[str, Any] | None = None,
        limit: int = 10,
    ) -> list[VectorSearchHit]: ...

    async def delete_by_filter(self, collection: str, filters: dict[str, Any]) -> None: ...
