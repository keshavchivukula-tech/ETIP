"""Provider-agnostic embedding port definitions."""

from typing import Protocol


class EmbeddingProvider(Protocol):
    """Port for generating dense text embeddings."""

    is_local: bool
    dimension: int

    async def embed_texts(self, texts: list[str], model: str) -> list[list[float]]: ...
