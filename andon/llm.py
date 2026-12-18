import asyncio
import random
import re
from time import perf_counter
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from andon.config import Settings
from andon.models import InferenceRequest, Metrics

Response = TypeVar("Response", bound=BaseModel)


def _rejects_reasoning_effort(response: httpx.Response) -> bool:
    if response.status_code not in (400, 422) or len(response.content) > 16_384:
        return False
    try:
        body = response.json()
    except ValueError:
        return False
    error = body.get("error", body) if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return False
    if error.get("param") == "reasoning_effort":
        return True
    message = error.get("message")
    return isinstance(message, str) and bool(
        re.search(r"\breasoning[_ -]effort\b", message, re.IGNORECASE)
    )


class InferenceError(RuntimeError):
    """Inference failed or returned an invalid response."""

    def __init__(self, message: str, category: str = "inference_configuration"):
        super().__init__(message)
        self.category = category


class Fireworks:
    def __init__(self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport
        self.metrics = Metrics()
        self.latency_ms = 0.0
        self._started_at: float | None = None
        self._inflight = 0
        self._usage_complete = True
        self._slots = asyncio.Semaphore(settings.max_inflight)

    async def __aenter__(self):
        key = self.settings.fireworks_api_key
        if not key or not key.get_secret_value().strip():
            raise InferenceError("FIREWORKS_API_KEY is required in live mode")
        self.client = httpx.AsyncClient(
            base_url=self.settings.fireworks_base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {key.get_secret_value()}"},
            http2=True,
            timeout=self.settings.gen_deadline_ms / 1000,
            transport=self.transport,
            follow_redirects=False,
            trust_env=False,
        )
        return self

    async def __aexit__(self, *_):
        await self.client.aclose()

    async def complete(
        self,
        model: str,
        prompt: str,
        response: type[Response],
        *,
        temperature: float = 0,
        max_tokens: int = 200,
        schema_output: bool = False,
        reasoning_effort: str | None = None,
        mutation_id: str | None = None,
    ) -> Response:
        if not model.strip():
            raise InferenceError("Configure the required Fireworks model identifier")
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
            "temperature": temperature,
            # Fireworks counts reasoning and visible JSON against this single limit.
            "max_tokens": max(max_tokens, 1024) if model == "auto" else max_tokens,
        }
        if schema_output:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": response.__name__, "schema": response.model_json_schema()},
            }
        if reasoning_effort is not None:
            payload["reasoning_effort"] = reasoning_effort
        headers = (
            {"x-nexus-providers": "fireworks"}
            if model == "auto" and self.settings.fireworks_nexus_only
            else None
        )
        request: InferenceRequest | None = None
        try:
            async with asyncio.timeout(self.settings.gen_deadline_ms / 1000):
                for attempt in range(self.settings.fireworks_max_retries + 1):
                    request = None
                    async with self._slots:
                        limit = self.settings.fireworks_request_limit
                        if limit is not None and self.metrics.model_calls >= limit:
                            raise InferenceError("Fireworks request limit reached", "request_limit")
                        self._inflight += 1
                        self.metrics.max_concurrency = max(
                            self.metrics.max_concurrency,
                            self._inflight,
                        )
                        started = perf_counter()
                        self.metrics.model_calls += 1
                        if self._started_at is None:
                            self._started_at = started
                        request = InferenceRequest(
                            response_schema=response.__name__,
                            mutation_id=mutation_id,
                            requested_reasoning_effort=reasoning_effort,
                            started_ms=(started - self._started_at) * 1000,
                        )
                        self.metrics.inference_requests.append(request)
                        try:
                            result = await self.client.post(
                                "chat/completions", json=payload, headers=headers
                            )
                        finally:
                            self._inflight -= 1
                            request.latency_ms = (perf_counter() - started) * 1000
                            self.latency_ms += request.latency_ms
                    request.http_status = result.status_code
                    if attempt < self.settings.fireworks_max_retries and (
                        result.status_code == 429 or result.status_code >= 500
                    ):
                        request.failure_category = "http_status"
                        await asyncio.sleep(0.2 + random.random() * 0.05)
                        continue
                    result.raise_for_status()
                    body = result.json()
                    if not isinstance(body, dict):
                        raise InferenceError(
                            "Fireworks returned an invalid envelope", "invalid_envelope"
                        )
                    served = body.get("model")
                    if isinstance(served, str) and re.fullmatch(r"[A-Za-z0-9._:/-]{1,160}", served):
                        request.served_model = served
                        self.metrics.served_models[served] = (
                            self.metrics.served_models.get(served, 0) + 1
                        )
                    self._usage(body.get("usage"), request)
                    choices = body.get("choices")
                    if (
                        not isinstance(choices, list)
                        or not choices
                        or not isinstance(choices[0], dict)
                    ):
                        raise InferenceError(
                            "Fireworks response omitted the first completion choice",
                            "missing_choice",
                        )
                    choice = choices[0]
                    finish = choice.get("finish_reason")
                    if isinstance(finish, str) and re.fullmatch(r"[a-z_]{1,32}", finish):
                        request.finish_reason = finish
                    if finish == "length":
                        raise InferenceError(
                            "Fireworks exhausted the output token budget", "truncated"
                        )
                    message = choice.get("message")
                    if not isinstance(message, dict):
                        raise InferenceError(
                            "Fireworks response omitted the assistant message", "missing_message"
                        )
                    content = message.get("content")
                    if not isinstance(content, str) or not content.strip():
                        raise InferenceError(
                            "Fireworks returned no visible JSON content", "missing_content"
                        )
                    try:
                        return response.model_validate_json(content)
                    except ValidationError as exc:
                        known_fields = {"edits", "site", "replacement", *response.model_fields}
                        errors = exc.errors(
                            include_url=False, include_context=False, include_input=False
                        )[:8]
                        request.validation_errors = [
                            {
                                "code": error["type"],
                                "path": ".".join(
                                    str(part)
                                    if isinstance(part, int) or part in known_fields
                                    else "<unknown>"
                                    for part in error["loc"]
                                ),
                            }
                            for error in errors
                        ]
                        error_type = errors[0]["type"]
                        category = "invalid_json" if error_type == "json_invalid" else "schema"
                        raise InferenceError(
                            f"Fireworks {response.__name__} response failed validation ({error_type})",
                            category,
                        ) from None
        except InferenceError as exc:
            if request is not None:
                request.failure_category = exc.category
                if request.prompt_tokens is None or request.completion_tokens is None:
                    self._usage_complete = False
                    self.metrics.cost_usd = None
            raise
        except asyncio.CancelledError:
            if request is not None and request.http_status is None:
                request.failure_category = "cancelled"
                self._usage_complete = False
                self.metrics.cost_usd = None
            raise
        except (httpx.HTTPError, TimeoutError, ValueError) as exc:
            self._usage_complete = False
            self.metrics.cost_usd = None
            if isinstance(exc, httpx.HTTPStatusError):
                category = "http_status"
                message = f"Fireworks request returned HTTP {exc.response.status_code}"
                if reasoning_effort is not None and _rejects_reasoning_effort(exc.response):
                    category = "reasoning_effort_rejected"
                    message += " for the configured reasoning_effort"
            elif isinstance(exc, (TimeoutError, httpx.TimeoutException)):
                category = "request_timeout"
                message = "Fireworks request timed out"
            elif isinstance(exc, httpx.HTTPError):
                category = "transport"
                message = "Fireworks request failed"
            else:
                category = "invalid_envelope_json"
                message = "Fireworks returned invalid envelope JSON"
            if request is not None:
                request.failure_category = category
            raise InferenceError(message, category) from None
        raise InferenceError("Fireworks request failed")

    def _usage(self, usage: object, request: InferenceRequest) -> None:
        fields = ("prompt_tokens", "completion_tokens")
        values = usage if isinstance(usage, dict) else {}
        for field in fields:
            value = values.get(field)
            if type(value) is int and value >= 0:
                setattr(request, field, value)
                setattr(self.metrics, field, (getattr(self.metrics, field) or 0) + value)
            else:
                self._usage_complete = False
        details = values.get("completion_tokens_details")
        reasoning = details.get("reasoning_tokens") if isinstance(details, dict) else None
        if type(reasoning) is int and reasoning >= 0:
            request.reasoning_tokens = reasoning
        prices = self.settings.price_in_per_m, self.settings.price_out_per_m
        tokens = self.metrics.prompt_tokens, self.metrics.completion_tokens
        if self._usage_complete and all(value is not None for value in (*prices, *tokens)):
            self.metrics.cost_usd = (tokens[0] * prices[0] + tokens[1] * prices[1]) / 1_000_000
        else:
            self.metrics.cost_usd = None
