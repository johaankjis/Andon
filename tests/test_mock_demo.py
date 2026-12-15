import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mock_demo_stops_and_passes_after_rework(tmp_path):
    output = tmp_path / "andon"
    recordings = tmp_path / "recordings"
    completed = subprocess.run(
        [
            sys.executable,
            "scripts/mock_demo.py",
            "--record",
            str(recordings),
        ],
        cwd=ROOT,
        env={**os.environ, "FIREWORKS_API_KEY": "", "ANDON_DATA_DIR": str(output)},
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert len(list((output / "receipts").glob("*.json"))) == 2
    stopped = [
        json.loads(line) for line in (recordings / "mock-stopped.jsonl").read_text().splitlines()
    ]
    shipped = [
        json.loads(line) for line in (recordings / "mock-shipped.jsonl").read_text().splitlines()
    ]
    for stream, verdict in ((stopped, "cord"), (shipped, "pass")):
        assert stream[0]["data"]["inference_mode"] == "mock"
        assert [event["seq"] for event in stream] == sorted({event["seq"] for event in stream})
        final = next(event["data"] for event in stream if event["type"] == "run.finished")
        assert final["verdict"] == verdict
        assert final["metrics"]["model_calls"] == 0
        assert final["metrics"]["cost_usd"] is None
        assert final["metrics"]["killed"] > 0
    assert any(event["type"] == "mutant.survived" for event in stopped)
    assert any(event["type"] == "rework.sent" for event in stopped)
    assert any(
        event["type"] == "mutant.proposed" and event["data"]["parent_ids"] for event in stopped
    )
    assert all(event["type"] != "mutant.survived" for event in shipped)

    def fingerprints(trace, outcome):
        outcomes = {event["data"]["id"] for event in trace if event["type"] == outcome}
        return {
            (data["file"], data["original"], data["replacement"])
            for event in trace
            if event["type"] == "mutant.proposed" and (data := event["data"])["id"] in outcomes
        }

    assert fingerprints(stopped, "mutant.survived") <= fingerprints(shipped, "mutant.killed")
    assert any(
        event["type"] == "mutant.proposed" and len(event["data"]["parent_ids"]) == 2
        for event in stopped
    )
