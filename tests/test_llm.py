import json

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
        with pytest.raises(
            InferenceError, match=r"ResponseBody response failed validation \(json_invalid\)"
        ):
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


@pytest.mark.asyncio
async def test_nexus_auto_limits_routing_and_records_the_served_model():
    def route(request):
        assert request.headers["x-nexus-providers"] == "fireworks"
        return httpx.Response(
            200,
            json={
                "model": "accounts/fireworks/models/fixture",
                "choices": [{"message": {"content": '{"key":"fixture"}'}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 3},
            },
        )

    settings = Settings(fireworks_api_key="fixture", fireworks_nexus_only=True)
    async with Fireworks(settings, transport=httpx.MockTransport(route)) as client:
        await client.complete("auto", "test", ResponseBody)
        assert client.metrics.served_models == {"accounts/fireworks/models/fixture": 1}
        assert client.metrics.prompt_tokens == 4
        assert client.metrics.completion_tokens == 3


@pytest.mark.asyncio
async def test_nexus_smoke_can_disable_automatic_retries():
    def route(_request):
        return httpx.Response(429, json={"error": {"message": "fixture"}})

    settings = Settings(fireworks_api_key="fixture", fireworks_max_retries=0)
    async with Fireworks(settings, transport=httpx.MockTransport(route)) as client:
        with pytest.raises(InferenceError, match="HTTP 429"):
            await client.complete("auto", "test", ResponseBody)
        assert client.metrics.model_calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("content", [None, '{"key":"fixture"}'])
async def test_nexus_auto_preserves_usage_when_reasoning_exhausts_output_budget(content):
    def route(request):
        payload = json.loads(request.content)
        assert payload["max_tokens"] == 1024
        assert payload["reasoning_effort"] == "low"
        assert payload["response_format"] == {"type": "json_object"}
        return httpx.Response(
            200,
            json={
                "model": "fixture-reasoning-model",
                "choices": [{"finish_reason": "length", "message": {"content": content}}],
                "usage": {
                    "prompt_tokens": 12,
                    "completion_tokens": 1024,
                    "completion_tokens_details": {"reasoning_tokens": 1024},
                },
            },
        )

    settings = Settings(fireworks_api_key="fixture", fireworks_max_retries=0)
    async with Fireworks(settings, transport=httpx.MockTransport(route)) as client:
        with pytest.raises(InferenceError, match="output token budget"):
            await client.complete(
                "auto", "test", ResponseBody, max_tokens=300, reasoning_effort="low"
            )
        assert client.metrics.served_models == {"fixture-reasoning-model": 1}
        assert client.metrics.completion_tokens == 1024
        request = client.metrics.inference_requests[0]
        assert request.finish_reason == "length"
        assert request.failure_category == "truncated"
        assert request.requested_reasoning_effort == "low"
        assert request.reasoning_tokens == 1024
        assert request.served_model == "fixture-reasoning-model"
        assert request.http_status == 200
        assert request.latency_ms > 0
        assert client.metrics.model_calls == 1


@pytest.mark.asyncio
async def test_request_limit_prevents_an_extra_http_attempt():
    def route(_request):
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"key":"fixture"}'}}]},
        )

    settings = Settings(fireworks_api_key="fixture", fireworks_request_limit=1)
    async with Fireworks(settings, transport=httpx.MockTransport(route)) as client:
        await client.complete("auto", "test", ResponseBody)
        with pytest.raises(InferenceError, match="request limit reached"):
            await client.complete("auto", "test", ResponseBody)
        assert client.metrics.model_calls == 1
        assert client.metrics.inference_requests[0].started_ms == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("message", "diagnostic"),
    [
        (None, "omitted the assistant message"),
        ({"reasoning_content": "reasoning only"}, "no visible JSON"),
        ({"content": ' ```json\n{"edits": []}\n```'}, "json_invalid"),
        ({"content": '{"edits": [{"site": 1, "replacement": "<="}]}'}, "missing"),
        (
            {"content": '{"edits": [{"site": "1", "replacement": "<="}], "rationale": "Test"}'},
            "int_type",
        ),
        (
            {
                "content": '{"edits": [{"site": 1, "replacement": "<=", "line": 37}], "rationale": "Test"}'
            },
            "extra_forbidden",
        ),
    ],
)
async def test_mutation_plan_response_rejection_remains_strict(message, diagnostic):
    from andon.swarm.edits import MutationPlan

    def route(request):
        payload = json.loads(request.content)
        assert payload["reasoning_effort"] == "none"
        format_ = payload["response_format"]
        assert format_["type"] == "json_schema"
        assert format_["json_schema"]["schema"]["$defs"]["SiteEdit"]["required"] == [
            "site",
            "replacement",
        ]
        return httpx.Response(
            200, json={"choices": [{"finish_reason": "stop", "message": message}]}
        )

    async with Fireworks(
        Settings(fireworks_api_key="fixture"), transport=httpx.MockTransport(route)
    ) as client:
        with pytest.raises(InferenceError, match=diagnostic):
            await client.complete(
                "auto",
                "fixture",
                MutationPlan,
                schema_output=True,
                reasoning_effort="none",
            )


async def test_schema_diagnostics_keep_known_paths_and_omit_rejected_values():
    from andon.swarm.edits import MutationPlan

    def route(request):
        payload = json.loads(request.content)
        assert "reasoning_effort" not in payload
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "content": '{"edits":[{"site":"sensitive-value","secret-field":42}]}'
                        },
                    }
                ]
            },
        )

    async with Fireworks(
        Settings(fireworks_api_key="fixture"), transport=httpx.MockTransport(route)
    ) as client:
        with pytest.raises(InferenceError) as failure:
            await client.complete(
                "auto", "fixture", MutationPlan, schema_output=True, mutation_id="m_1_0"
            )
        assert failure.value.category == "schema"
        call = client.metrics.inference_requests[0]
        assert call.mutation_id == "m_1_0"
        assert call.failure_category == "schema"
        assert {"code": "int_type", "path": "edits.0.site"} in call.validation_errors
        assert {"code": "extra_forbidden", "path": "edits.0.<unknown>"} in call.validation_errors
        assert "sensitive-value" not in call.model_dump_json()
        assert "secret-field" not in call.model_dump_json()


@pytest.mark.parametrize(
    ("status", "error", "category"),
    [
        (
            400,
            {"param": "reasoning_effort", "message": "private fixture"},
            "reasoning_effort_rejected",
        ),
        (
            422,
            {"message": "Unsupported reasoning effort: private fixture"},
            "reasoning_effort_rejected",
        ),
        (400, {"message": "Unsupported response_format: private fixture"}, "http_status"),
    ],
)
async def test_nexus_does_not_drop_rejected_effort_or_record_provider_error(
    status, error, category
):
    def route(request):
        assert json.loads(request.content)["reasoning_effort"] == "low"
        return httpx.Response(status, json={"error": error})

    async with Fireworks(
        Settings(fireworks_api_key="fixture"), transport=httpx.MockTransport(route)
    ) as client:
        with pytest.raises(InferenceError, match=f"HTTP {status}") as failure:
            await client.complete("auto", "fixture", ResponseBody, reasoning_effort="low")
        assert "private fixture" not in str(failure.value)
        assert failure.value.category == category
        assert client.metrics.model_calls == 1
        request = client.metrics.inference_requests[0]
        assert request.failure_category == category
        assert request.requested_reasoning_effort == "low"
        assert "private fixture" not in request.model_dump_json()
