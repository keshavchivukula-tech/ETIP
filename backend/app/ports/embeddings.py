"""Provider-agnostic embedding port definitions."""

from typing import List, Protocol


class EmbeddingProvider(Protocol):
    """Port for generating dense text embeddings."""

    is_local: bool
    dimension: int

    async def embed_texts(self, texts: List[str], model: str) -> List[List[float]]: ...
