from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class Style(StrEnum):
    BOUNDARY = "boundary"
    ARITHMETIC = "arithmetic"
    LOGIC = "logic"
    STATE = "state"
    GUARD = "guard"
    TIME = "time"
    NULL = "null"


class MutantStatus(StrEnum):
    PROPOSED = "proposed"
    INVALID = "invalid"
    EQUIVALENT = "equivalent"
    KILLED = "killed"
    SURVIVED = "survived"
    ERROR = "error"


class Verdict(StrEnum):
    PASS = "pass"
    CORD = "cord"
    ESCALATE = "escalate"
    UNVERIFIED = "unverified"


class Hunk(BaseModel):
    file: str
    start: int = Field(ge=1)
    end: int = Field(ge=1)
    text: str

    @model_validator(mode="after")
    def ordered(self):
        if self.end < self.start:
            raise ValueError("end precedes start")
        return self


class Mutant(BaseModel):
    id: str
    generation: int = Field(ge=1)
    parent_ids: list[str] = Field(default_factory=list)
    style: Style
    file: str
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)
    original: str
    replacement: str
    rationale: str
    status: MutantStatus = MutantStatus.PROPOSED
    killed_by: list[str] = Field(default_factory=list)
    latency_ms: float = Field(default=0, ge=0)

    @model_validator(mode="after")
    def ordered(self):
        if self.line_end < self.line_start:
            raise ValueError("line_end precedes line_start")
        return self


EventType = Literal[
    "run.started",
    "ticket.stage",
    "gen.started",
    "mutant.proposed",
    "mutant.rejected",
    "mutant.killed",
    "mutant.survived",
    "scent.updated",
    "specialists.updated",
    "gen.finished",
    "cord.pulled",
    "rework.sent",
    "run.finished",
    "receipt.ready",
]


class Event(BaseModel):
    ts: datetime
    run_id: str
    seq: int = Field(ge=0)
    type: EventType
    data: dict[str, Any] = Field(default_factory=dict)


class InferenceRequest(BaseModel):
    response_schema: str
    mutation_id: str | None = None
    failure_category: str | None = None
    validation_errors: list[dict[str, str]] = Field(default_factory=list)
    started_ms: float = 0
    latency_ms: float = 0
    http_status: int | None = None
    served_model: str | None = None
    finish_reason: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    requested_reasoning_effort: str | None = None
    reasoning_tokens: int | None = None


class Metrics(BaseModel):
    attacks: int = 0
    valid: int = 0
    killed: int = 0
    survived: int = 0
    rejected: int = 0
    wall_ms: float = 0
    model_calls: int = 0
    served_models: dict[str, int] = Field(default_factory=dict)
    inference_requests: list[InferenceRequest] = Field(default_factory=list)
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost_usd: float | None = None
    open_model_share: float | None = None
    phase_ms: dict[str, float] = Field(default_factory=dict)
    max_concurrency: int = 0


class InspectionResult(BaseModel):
    run_id: str
    verdict: Verdict
    inference_mode: Literal["mock", "live"]
    metrics: Metrics
    orders: list[str] = Field(default_factory=list)
    survivors: list[Mutant] = Field(default_factory=list)
    uncovered: list[str] = Field(default_factory=list)
    unmutated: list[str] = Field(default_factory=list)
    deleted: list[str] = Field(default_factory=list)
    replacements: list[str] = Field(default_factory=list)
    message: str = ""
    round: int = 0
