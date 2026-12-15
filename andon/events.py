"""Disk-backed JSONL events shared by inspection, replay, and the SSE server."""

import asyncio
import fcntl
import math
import os
import re
from collections.abc import AsyncIterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from andon.models import Event, EventType

_RUN_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


def check_run_id(run_id: str) -> str:
    if _RUN_ID.fullmatch(run_id) is None:
        raise ValueError("Invalid run ID")
    return run_id


def _utc(timestamp: datetime) -> datetime:
    return timestamp.astimezone(UTC) if timestamp.tzinfo else timestamp.replace(tzinfo=UTC)


def _parse(raw: bytes, *, tolerate_tail: bool = False) -> list[Event]:
    events = []
    offset = 0
    for line in raw.splitlines(keepends=True):
        offset += len(line)
        if not line.strip():
            continue
        try:
            events.append(Event.model_validate_json(line))
        except ValidationError:
            if tolerate_tail and offset == len(raw) and not line.endswith(b"\n"):
                break
            raise
    return events


def _read(path: Path, *, tolerate_tail: bool = True) -> list[Event]:
    with path.open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_SH)
        return _parse(handle.read(), tolerate_tail=tolerate_tail)


def _sequence_order(events: list[Event]) -> list[Event]:
    return sorted(events, key=lambda item: item.seq)


def event_id(event: Event) -> str:
    return f"{event.run_id}:{event.seq}"


def _ordering(event: Event) -> tuple[datetime, str, int]:
    return _utc(event.ts), event.run_id, event.seq


@contextmanager
def _directory_lock(directory: Path, mode: int):
    # Serialize append and history snapshots across separate CLI/server processes.
    descriptor = os.open(directory, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(descriptor, mode)
        yield
    finally:
        os.close(descriptor)


class EventLog:
    def __init__(self, data_dir: Path):
        self.directory = Path(data_dir) / "events"

    def _path(self, run_id: str) -> Path:
        return self.directory / f"{check_run_id(run_id)}.jsonl"

    def _emit(self, run_id: str, type: EventType, data: dict) -> Event:
        path = self._path(run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with _directory_lock(path.parent, fcntl.LOCK_EX), path.open("a+b") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            handle.seek(0)
            raw = handle.read()
            events = _parse(raw, tolerate_tail=True)
            previous = max(events, key=lambda event: event.seq, default=None)
            timestamp = datetime.now(UTC)
            if previous is not None:
                timestamp = max(timestamp, _utc(previous.ts))
            event = Event(
                ts=timestamp,
                run_id=run_id,
                seq=previous.seq + 1 if previous else 1,
                type=type,
                data=data,
            )
            encoded = event.model_dump_json().encode() + b"\n"
            if raw and not raw.endswith(b"\n"):
                _, _, tail = raw.rpartition(b"\n")
                if _parse(tail, tolerate_tail=True):
                    handle.write(b"\n")
                else:
                    handle.truncate(len(raw) - len(tail))
            handle.write(encoded)
        return event

    async def emit(self, run_id: str, type: EventType, data: dict) -> Event:
        return await asyncio.to_thread(self._emit, run_id, type, data)

    def _read_run(self, run_id: str) -> list[Event]:
        try:
            return _sequence_order(_read(self._path(run_id)))
        except FileNotFoundError:
            return []

    async def read(self, run_id: str) -> list[Event]:
        return await asyncio.to_thread(self._read_run, run_id)

    def _read_runs(self) -> dict[str, list[Event]]:
        runs = {}
        try:
            with _directory_lock(self.directory, fcntl.LOCK_SH):
                for path in self.directory.glob("*.jsonl"):
                    if not _RUN_ID.fullmatch(path.stem):
                        continue
                    try:
                        events = self._read_run(path.stem)
                    except ValidationError:
                        # A damaged historical log should not prevent reading other runs.
                        continue
                    if events:
                        runs[path.stem] = events
        except FileNotFoundError:
            pass
        return runs

    async def read_runs(self) -> dict[str, list[Event]]:
        return await asyncio.to_thread(self._read_runs)

    async def replay(self, path: Path, *, speed: float = 1.0) -> list[str]:
        if not math.isfinite(speed) or speed <= 0:
            raise ValueError("Replay speed must be positive and finite")
        events = await asyncio.to_thread(_read, Path(path), tolerate_tail=False)
        ids: dict[str, str] = {}
        previous: datetime | None = None
        for event in events:
            timestamp = _utc(event.ts)
            if previous is not None:
                delay = (timestamp - previous).total_seconds() / speed
                if delay > 0:
                    await asyncio.sleep(delay)
            previous = timestamp
            if event.run_id not in ids:
                ids[event.run_id] = f"r_{uuid4().hex}"
            target = ids[event.run_id]
            data = event.data
            if event.type == "run.started":
                data = {**data, "recorded": True}
            if event.type == "ticket.stage" and data.get("ticket_id") == event.run_id:
                data = {**data, "ticket_id": target}
            await self.emit(target, event.type, data)
        return list(ids.values())

    async def stream(self, last_event_id: str | None = None) -> AsyncIterator[Event]:
        """Follow the shared event directory and resume after a historical SSE cursor."""
        cursor = last_event_id
        seen: dict[str, int] = {}
        while True:
            pending = sorted(
                (event for events in (await self.read_runs()).values() for event in events),
                key=_ordering,
            )
            if cursor is not None:
                for index, event in enumerate(pending):
                    if event_id(event) == cursor:
                        for prior in pending[: index + 1]:
                            seen[prior.run_id] = max(seen.get(prior.run_id, -1), prior.seq)
                        break
                cursor = None
            for event in pending:
                if event.seq > seen.get(event.run_id, -1):
                    seen[event.run_id] = event.seq
                    yield event
            await asyncio.sleep(0.2)
