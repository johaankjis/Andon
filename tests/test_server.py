import asyncio
import json

from httpx import ASGITransport, AsyncClient

from andon.events import EventLog
from andon.server import create_app


async def test_history_and_run_details(tmp_path):
    log = EventLog(tmp_path)
    app = create_app(tmp_path)
    hunk = {"file": "refunds.py", "start": 2, "end": 2, "text": "    return cents\n"}
    await log.emit("r_history", "run.started", {"hunks": [hunk], "inference_mode": "mock"})
    await log.emit("r_history", "run.finished", {"verdict": "pass", "metrics": {"killed": 5}})

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        history = await client.get("/runs", headers={"Origin": "http://localhost:5173"})
        assert history.headers["access-control-allow-origin"] == "http://localhost:5173"
        assert history.json()[0]["run_id"] == "r_history"
        assert history.json()[0]["metrics"] == {"killed": 5}
        detail = (await client.get("/runs/r_history")).json()
        assert detail["hunks"] == [hunk]
        assert detail["inference_mode"] == "mock"
        assert [event["type"] for event in detail["events"]] == ["run.started", "run.finished"]
        assert (await client.get("/runs/missing")).status_code == 404


async def test_sse_reconnect_replays_historical_events_then_streams_new_writer(tmp_path):
    log = EventLog(tmp_path)
    await log.emit("r_first", "run.started", {})
    await log.emit("r_first", "run.finished", {})
    await log.emit("r_second", "run.started", {})
    app = create_app(tmp_path)
    frames = []
    disconnect = asyncio.Event()

    async def receive():
        await disconnect.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        if message["type"] == "http.response.start":
            assert dict(message["headers"])[b"content-type"].startswith(b"text/event-stream")
            return
        payload = message.get("body", b"").decode()
        if payload.startswith("id:"):
            frames.append(payload)
        if len(frames) == 3:
            disconnect.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1",
        "method": "GET",
        "path": "/events/stream",
        "scheme": "http",
        "query_string": b"",
        "server": ("test", 80),
        "headers": [(b"last-event-id", b"r_first:1")],
    }

    async def complete_run():
        while len(frames) < 2:
            await asyncio.sleep(0.01)
        await EventLog(tmp_path).emit("r_second", "run.finished", {"verdict": "pass"})

    await asyncio.wait_for(asyncio.gather(app(scope, receive, send), complete_run()), 3)
    assert [frame.splitlines()[0] for frame in frames] == [
        "id: r_first:2",
        "id: r_second:1",
        "id: r_second:2",
    ]
    envelopes = [json.loads(frame.splitlines()[1].removeprefix("data: ")) for frame in frames]
    assert envelopes[-1]["type"] == "run.finished"
    assert envelopes[-1]["data"] == {"verdict": "pass"}
