"""Serve run history and the shared event stream to the factory dashboard."""

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from sse_starlette.sse import EventSourceResponse

from andon.events import EventLog, event_id
from andon.models import Event


def _summary(run_id: str, events: list[Event]) -> dict[str, Any]:
    started = next((event for event in events if event.type == "run.started"), events[0])
    finished = next((event for event in reversed(events) if event.type == "run.finished"), None)
    return {
        "run_id": run_id,
        "started_at": started.ts,
        "finished_at": finished.ts if finished else None,
        "repo": started.data.get("repo"),
        "base": started.data.get("base"),
        "task": started.data.get("task"),
        "ultra": started.data.get("ultra"),
        "inference_mode": started.data.get("inference_mode"),
        "recorded": started.data.get("recorded", False),
        "changed_lines": started.data.get("changed_lines"),
        "verdict": finished.data.get("verdict") if finished else None,
        "metrics": finished.data.get("metrics") if finished else None,
    }


def create_app(data_dir: Path) -> FastAPI:
    app = FastAPI()
    log = EventLog(data_dir)
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"http://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?",
        allow_methods=["GET"],
        allow_headers=["Last-Event-ID"],
    )

    @app.get("/events/stream")
    async def stream(request: Request) -> EventSourceResponse:
        async def generate() -> AsyncIterator[dict[str, str]]:
            async for event in log.stream(request.headers.get("last-event-id")):
                yield {"id": event_id(event), "data": event.model_dump_json()}

        return EventSourceResponse(generate())

    @app.get("/runs")
    async def runs() -> list[dict[str, Any]]:
        history = await log.read_runs()
        summaries = [_summary(run_id, events) for run_id, events in history.items()]
        return sorted(
            summaries,
            key=lambda row: (row["started_at"].timestamp(), row["run_id"]),
            reverse=True,
        )

    @app.get("/runs/{run_id}")
    async def run_detail(run_id: str) -> dict[str, Any]:
        try:
            events = await log.read(run_id)
        except ValidationError as exc:
            raise HTTPException(500, "Run event log is invalid") from exc
        except ValueError as exc:
            raise HTTPException(404, "Run not found") from exc
        if not events:
            raise HTTPException(404, "Run not found")
        started = next((event.data for event in events if event.type == "run.started"), {})
        receipt = next(
            (event.data for event in reversed(events) if event.type == "receipt.ready"), {}
        )
        return {
            **_summary(run_id, events),
            "hunks": started.get("hunks", []),
            "receipt": receipt or None,
            "events": events,
        }

    return app
