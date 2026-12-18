from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", populate_by_name=True)

    inference_mode: Literal["mock", "live"] = Field("mock", alias="ANDON_INFERENCE_MODE")
    data_dir: Path = Field(Path(".andon"), alias="ANDON_DATA_DIR")
    mock_latency_ms: int = Field(0, ge=0, alias="ANDON_MOCK_LATENCY_MS")
    seed: int = Field(0, alias="ANDON_SEED")
    recheck_receipt: Path | None = Field(None, alias="ANDON_RECHECK_RECEIPT")
    task: str = Field("", alias="ANDON_TASK")
    generations: int = Field(3, gt=0, alias="ANDON_GENERATIONS")
    population: int = Field(40, gt=0, alias="ANDON_POPULATION")
    evaporation: float = Field(0.5, ge=0, le=1, alias="ANDON_EVAPORATION")
    deposit: float = Field(1, ge=0, alias="ANDON_DEPOSIT")
    explore: float = Field(0.25, ge=0, le=1, alias="ANDON_EXPLORE")
    breed_share: float = Field(0.3, ge=0, le=1, alias="ANDON_BREED_SHARE")
    max_rounds: int = Field(2, ge=0, alias="ANDON_MAX_ROUNDS")
    max_inflight: int = Field(32, gt=0, alias="ANDON_MAX_INFLIGHT")
    max_test_workers: int = Field(4, gt=0, alias="ANDON_MAX_TEST_WORKERS")
    gen_deadline_ms: int = Field(6000, gt=0, alias="ANDON_GEN_DEADLINE_MS")
    baseline_timeout_s: float = Field(
        30, gt=0, allow_inf_nan=False, alias="ANDON_BASELINE_TIMEOUT_S"
    )
    test_timeout_s: float = Field(5, gt=0, allow_inf_nan=False, alias="ANDON_TEST_TIMEOUT_S")
    sandbox_backend: Literal["disabled", "rootless-docker", "reviewed-demo"] = Field(
        "disabled", alias="ANDON_SANDBOX_BACKEND"
    )
    sandbox_docker_socket: Path | None = Field(None, alias="ANDON_SANDBOX_DOCKER_SOCKET")
    sandbox_image: str = Field("", alias="ANDON_SANDBOX_IMAGE")
    price_in_per_m: float | None = Field(None, ge=0, alias="ANDON_PRICE_IN_PER_M")
    price_out_per_m: float | None = Field(None, ge=0, alias="ANDON_PRICE_OUT_PER_M")
    fireworks_base_url: str = Field(
        "https://api.fireworks.ai/inference/v1",
        alias="FIREWORKS_BASE_URL",
    )
    fireworks_generation_reasoning_effort: Literal["none", "low"] | None = Field(
        None,
        alias="FIREWORKS_GENERATION_REASONING_EFFORT",
    )
    fireworks_judge_reasoning_effort: Literal["medium", "high"] | None = Field(
        None,
        alias="FIREWORKS_JUDGE_REASONING_EFFORT",
    )
    fireworks_request_limit: int | None = Field(None, gt=0, alias="FIREWORKS_REQUEST_LIMIT")
    live_rework_request_limit: int | None = Field(
        None, ge=0, alias="ANDON_LIVE_REWORK_REQUEST_LIMIT"
    )
    fireworks_max_retries: int = Field(1, ge=0, le=3, alias="FIREWORKS_MAX_RETRIES")
    fireworks_nexus_only: bool = Field(False, alias="FIREWORKS_NEXUS_ONLY")
    fireworks_api_key: SecretStr | None = Field(None, alias="FIREWORKS_API_KEY")
    fireworks_swarm_model: str = Field("", alias="FIREWORKS_SWARM_MODEL")
    fireworks_judge_model: str = Field("", alias="FIREWORKS_JUDGE_MODEL")
    fireworks_slow_model: str = Field("", alias="FIREWORKS_SLOW_MODEL")
