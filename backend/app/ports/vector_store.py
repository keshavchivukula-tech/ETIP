"""Vector database port definitions."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Protocol


@dataclass(frozen=True)
class VectorPoint:
    point_id: str
    vector: List[float]
    payload: Dict[str, Any]


@dataclass(frozen=True)
class VectorSearchHit:
    point_id: str
    score: float
    payload: Dict[str, Any]


class VectorStore(Protocol):
    """Port implemented by Qdrant or alternative vector store adapters."""

    async def ensure_collection(self, name: str, dimension: int) -> None: ...

    async def upsert(self, collection: str, points: List[VectorPoint]) -> None: ...

    async def search(
        self,
        collection: str,
        query_vector: List[float],
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 10,
    ) -> List[VectorSearchHit]: ...

    async def delete_by_filter(self, collection: str, filters: Dict[str, Any]) -> None: ...
