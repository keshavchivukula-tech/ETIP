"""Concrete EmbeddingProvider adapters for Ollama and OpenAI-compatible APIs."""

from typing import List

import httpx


class OllamaEmbeddingAdapter:
    """Generates embeddings using a local Ollama server."""

    is_local: bool = True

    def __init__(self, base_url: str = "http://localhost:11434", dimension: int = 768) -> None:
        self._base_url = base_url.rstrip("/")
        self.dimension = dimension

    async def embed_texts(self, texts: List[str], model: str) -> List[List[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{self._base_url}/api/embed",
                json={"model": model, "input": texts},
            )
            resp.raise_for_status()
            data = resp.json()
        embeddings = data.get("embeddings", [])
        if embeddings:
            self.dimension = len(embeddings[0])
        return embeddings


class OpenAIEmbeddingAdapter:
    """Generates embeddings using OpenAI or OpenAI-compatible /embeddings endpoint."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        is_local: bool = False,
        dimension: int = 1536,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self.is_local = is_local
        self.dimension = dimension

    async def embed_texts(self, texts: List[str], model: str) -> List[List[float]]:
        if not texts:
            return []
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                f"{self._base_url}/embeddings",
                json={"model": model, "input": texts},
                headers=headers,
            )
            resp.raise_for_status()
            data = resp.json()
        items = sorted(data.get("data", []), key=lambda x: x["index"])
        vectors = [item["embedding"] for item in items]
        if vectors:
            self.dimension = len(vectors[0])
        return vectors
