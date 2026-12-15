import asyncio
import json
from datetime import UTC, datetime, timedelta

import pytest

from andon import events
from andon.models import Event


async def test_separate_log_writers_append_unique_ordered_envelopes(tmp_path):
    first = events.EventLog(tmp_path)
    second = events.EventLog(tmp_path)
    await asyncio.gather(
        *[
            (first if number % 2 else second).emit(
                "r_concurrent", "ticket.stage", {"number": number}
            )
            for number in range(18)
        ]
    )
    disk = tmp_path / "events" / "r_concurrent.jsonl"
    envelopes = [json.loads(line) for line in disk.read_text().splitlines()]
    assert [event["seq"] for event in envelopes] == list(range(1, 19))
    assert {event["data"]["number"] for event in envelopes} == set(range(18))
    disk.write_bytes(disk.read_bytes() + b'{"partial":')
    assert len(await first.read("r_concurrent")) == 18
    clean = await second.emit("r_concurrent", "run.finished", {})
    assert clean.seq == 19
    assert len(await second.read("r_concurrent")) == 19
    with pytest.raises(ValueError, match="Invalid run ID"):
        await first.emit("../escape", "run.started", {})


async def test_replay_resets_ids_preserves_cross_run_order_and_scales_delays(tmp_path, monkeypatch):
    log = events.EventLog(tmp_path / "runtime")
    fixture = tmp_path / "replay.jsonl"
    start = datetime(2026, 12, 15, tzinfo=UTC)
    source = [
        Event(ts=start, run_id="old_a", seq=4, type="run.started"),
        Event(ts=start + timedelta(seconds=1), run_id="old_b", seq=7, type="run.started"),
        Event(
            ts=start + timedelta(seconds=3),
            run_id="old_a",
            seq=5,
            type="ticket.stage",
            data={"ticket_id": "old_a", "stage": "inspection"},
        ),
    ]
    fixture.write_text("\n".join(event.model_dump_json() for event in source))
    delays = []

    async def record_delay(seconds):
        delays.append(seconds)

    monkeypatch.setattr(events.asyncio, "sleep", record_delay)
    a, b = await log.replay(fixture, speed=2)
    assert {a, b}.isdisjoint({"old_a", "old_b"})
    assert delays == [0.5, 1.0]
    history = await log.read_runs()
    assert [event.seq for event in history[a]] == [1, 2]
    assert history[a][0].data["recorded"] is True
    assert history[a][1].data["ticket_id"] == a
    assert history[a][0].ts <= history[b][0].ts <= history[a][1].ts
    with pytest.raises(ValueError, match="positive"):
        await log.replay(fixture, speed=0)
