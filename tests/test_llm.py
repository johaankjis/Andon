import httpx
import pytest
from pydantic import BaseModel

from andon.config import Settings
from andon.llm import Fireworks, InferenceError


class ResponseBody(BaseModel):
    key: str


@pytest.mark.asyncio
async def test_http_request_and_reported_usage():
    def route(request):
        assert request.url.path.endswith("/inference/v1/chat/completions")
        assert request.headers["authorization"] == "Bearer fixture"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"key":"fixture"}'}}],
                "usage": {"prompt_tokens": 20, "completion_tokens": 10},
            },
        )

    settings = Settings(fireworks_api_key="fixture", price_in_per_m=2, price_out_per_m=3)
    async with Fireworks(settings, transport=httpx.MockTransport(route)) as client:
        assert await client.complete("fixture-model", "test", ResponseBody) == ResponseBody(
            key="fixture",
        )
        assert client.metrics.model_calls == 1
        assert client.metrics.cost_usd == pytest.approx(0.00007)


@pytest.mark.asyncio
async def test_malformed_completion():
    def route(_request):
        return httpx.Response(200, json={"choices": [{"message": {"content": "bad json"}}]})

    async with Fireworks(
        Settings(fireworks_api_key="fixture"),
        transport=httpx.MockTransport(route),
    ) as client:
        with pytest.raises(InferenceError):
            await client.complete("fixture-model", "test", ResponseBody)


@pytest.mark.asyncio
async def test_missing_credentials():
    with pytest.raises(InferenceError, match="FIREWORKS_API_KEY"):
        async with Fireworks(Settings(fireworks_api_key=None)):
            pytest.fail("entered client without key")


@pytest.mark.asyncio
async def test_missing_usage_keeps_run_cost_unavailable():
    calls = 0

    def route(_request):
        nonlocal calls
        calls += 1
        body = {"choices": [{"message": {"content": '{"key":"fixture"}'}}]}
        if calls == 1:
            body["usage"] = {"prompt_tokens": 20, "completion_tokens": 10}
        return httpx.Response(200, json=body)

    settings = Settings(fireworks_api_key="fixture", price_in_per_m=2, price_out_per_m=3)
    async with Fireworks(settings, transport=httpx.MockTransport(route)) as client:
        await client.complete("fixture-model", "test", ResponseBody)
        assert client.metrics.cost_usd is not None
        await client.complete("fixture-model", "test", ResponseBody)
        assert client.metrics.model_calls == 2
        assert client.metrics.cost_usd is None
