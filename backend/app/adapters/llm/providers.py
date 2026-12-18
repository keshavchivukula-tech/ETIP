"""Concrete LLMProvider adapters for OpenAI-compatible, Anthropic, Gemini, and Ollama."""

import time
from typing import Any

import httpx

from app.ports.llm import LLMMessage, LLMResponse


class OpenAICompatibleAdapter:
    """Adapter for OpenAI and OpenAI-compatible endpoints."""

    def __init__(
        self,
        *,
        provider_name: str,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        is_local: bool = False,
        timeout_s: float = 90.0,
    ) -> None:
        self.provider_name = provider_name
        self.is_local = is_local
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_s

    async def generate(
        self,
        messages: list[LLMMessage],
        model: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResponse:
        start = time.perf_counter()
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_schema is not None:
            payload["response_format"] = {"type": "json_object"}

        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(
                f"{self._base_url}/chat/completions", json=payload, headers=headers
            )
            resp.raise_for_status()
            data = resp.json()

        latency_ms = int((time.perf_counter() - start) * 1000)
        usage = data.get("usage", {})
        content = data["choices"][0]["message"]["content"]
        return LLMResponse(
            content=content,
            model=model,
            provider_name=self.provider_name,
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
            latency_ms=latency_ms,
        )

    async def health_check(self) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{self._base_url}/models", headers=headers)
            resp.raise_for_status()
            data = resp.json()
        models = [m.get("id") for m in data.get("data", [])[:25]]
        return {"ok": True, "models": models}


class OllamaAdapter:
    """Adapter for local/private Ollama server."""

    is_local: bool = True

    def __init__(
        self,
        *,
        provider_name: str = "ollama",
        base_url: str = "http://localhost:11434",
        timeout_s: float = 180.0,
    ) -> None:
        self.provider_name = provider_name
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_s

    async def generate(
        self,
        messages: list[LLMMessage],
        model: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResponse:
        start = time.perf_counter()
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        if json_schema is not None:
            payload["format"] = "json"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self._base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()

        latency_ms = int((time.perf_counter() - start) * 1000)
        return LLMResponse(
            content=data.get("message", {}).get("content", ""),
            model=model,
            provider_name=self.provider_name,
            prompt_tokens=int(data.get("prompt_eval_count", 0)),
            completion_tokens=int(data.get("eval_count", 0)),
            latency_ms=latency_ms,
            estimated_cost_usd=0.0,
        )

    async def health_check(self) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{self._base_url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
        models = [m.get("name") for m in data.get("models", [])]
        return {"ok": True, "models": models}


class AnthropicAdapter:
    """Adapter for Anthropic Messages API."""

    is_local: bool = False

    def __init__(
        self,
        *,
        provider_name: str,
        api_key: str,
        base_url: str = "https://api.anthropic.com",
        timeout_s: float = 90.0,
    ) -> None:
        self.provider_name = provider_name
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_s

    async def generate(
        self,
        messages: list[LLMMessage],
        model: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResponse:
        start = time.perf_counter()
        system_parts = [m.content for m in messages if m.role == "system"]
        chat_messages = [
            {"role": m.role, "content": m.content} for m in messages if m.role != "system"
        ]
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": chat_messages,
        }
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)

        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self._base_url}/v1/messages", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        latency_ms = int((time.perf_counter() - start) * 1000)
        usage = data.get("usage", {})
        text_blocks = [
            b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"
        ]
        return LLMResponse(
            content="\n".join(text_blocks),
            model=model,
            provider_name=self.provider_name,
            prompt_tokens=int(usage.get("input_tokens", 0)),
            completion_tokens=int(usage.get("output_tokens", 0)),
            latency_ms=latency_ms,
        )

    async def health_check(self) -> dict[str, Any]:
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{self._base_url}/v1/models", headers=headers)
            resp.raise_for_status()
            data = resp.json()
        models = [m.get("id") for m in data.get("data", [])[:25]]
        return {"ok": True, "models": models}


class GeminiAdapter:
    """Adapter for Google Gemini Generative Language API."""

    is_local: bool = False

    def __init__(
        self,
        *,
        provider_name: str,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout_s: float = 90.0,
    ) -> None:
        self.provider_name = provider_name
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout_s

    async def generate(
        self,
        messages: list[LLMMessage],
        model: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        json_schema: dict[str, Any] | None = None,
    ) -> LLMResponse:
        start = time.perf_counter()
        system_parts = [m.content for m in messages if m.role == "system"]
        contents = [
            {
                "role": "model" if m.role == "assistant" else "user",
                "parts": [{"text": m.content}],
            }
            for m in messages
            if m.role != "system"
        ]
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if json_schema is not None:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

        url = f"{self._base_url}/models/{model}:generateContent"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(url, params={"key": self._api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()

        latency_ms = int((time.perf_counter() - start) * 1000)
        candidates = data.get("candidates", [])
        text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts)
        usage = data.get("usageMetadata", {})
        return LLMResponse(
            content=text,
            model=model,
            provider_name=self.provider_name,
            prompt_tokens=int(usage.get("promptTokenCount", 0)),
            completion_tokens=int(usage.get("candidatesTokenCount", 0)),
            latency_ms=latency_ms,
        )

    async def health_check(self) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{self._base_url}/models", params={"key": self._api_key})
            resp.raise_for_status()
            data = resp.json()
        models = [m.get("name", "").replace("models/", "") for m in data.get("models", [])[:25]]
        return {"ok": True, "models": models}
