import unittest
from typing import Any, Dict, List, Optional

from app.adapters.llm.gateway import AIPolicy, LLMGateway, RouteSelection
from app.core.exceptions import PolicyViolationError
from app.ports.llm import LLMMessage, LLMResponse


class StubLLMProvider:
    def __init__(self, name: str, is_local: bool, fail: bool = False) -> None:
        self.provider_name = name
        self.is_local = is_local
        self.fail = fail
        self.calls = 0

    async def generate(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        json_schema: Optional[Dict[str, Any]] = None,
    ) -> LLMResponse:
        self.calls += 1
        if self.fail:
            raise RuntimeError("Provider down")
        return LLMResponse(content="ok", model=model, provider_name=self.provider_name)

    async def health_check(self) -> Dict[str, Any]:
        return {"ok": True}


class TestLLMGatewayPolicy(unittest.IsolatedAsyncioTestCase):
    async def test_local_only_blocks_cloud_provider(self) -> None:
        cloud = StubLLMProvider("openai", is_local=False)
        gateway = LLMGateway()
        route = RouteSelection(provider=cloud, model="gpt-4o")

        with self.assertRaises(PolicyViolationError) as ctx:
            await gateway.execute(
                route=route,
                ai_policy=AIPolicy.LOCAL_ONLY,
                messages=[LLMMessage(role="user", content="Extract reqs")],
            )
        self.assertEqual(ctx.exception.code, "AI_POLICY_LOCAL_ONLY_VIOLATION")
        self.assertEqual(cloud.calls, 0)

    async def test_local_only_allows_ollama_and_blocks_cloud_fallback(self) -> None:
        local_broken = StubLLMProvider("ollama", is_local=True, fail=True)
        cloud_fallback = StubLLMProvider("anthropic", is_local=False)
        gateway = LLMGateway()
        route = RouteSelection(
            provider=local_broken,
            model="qwen2.5:32b",
            fallback_provider=cloud_fallback,
            fallback_model="claude-3-7-sonnet",
        )

        with self.assertRaises(PolicyViolationError):
            await gateway.execute(
                route=route,
                ai_policy=AIPolicy.LOCAL_ONLY,
                messages=[LLMMessage(role="user", content="Extract reqs")],
            )
        self.assertEqual(local_broken.calls, 1)
        self.assertEqual(cloud_fallback.calls, 0)

    async def test_commercial_allowed_permits_cloud_and_local(self) -> None:
        cloud = StubLLMProvider("openai", is_local=False)
        gateway = LLMGateway()
        route = RouteSelection(provider=cloud, model="gpt-4o")
        res = await gateway.execute(
            route=route,
            ai_policy=AIPolicy.COMMERCIAL_ALLOWED,
            messages=[LLMMessage(role="user", content="hello")],
        )
        self.assertEqual(res.content, "ok")
        self.assertEqual(cloud.calls, 1)


if __name__ == "__main__":
    unittest.main()
