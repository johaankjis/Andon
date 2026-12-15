import json
import subprocess

from typer.testing import CliRunner

from andon import sandbox
from andon.cli import app
from andon.gate import GateState


def test_state_is_scoped_to_the_task_and_commit(tmp_path):
    state = GateState(tmp_path)
    with state.acquire():
        assert state.round("first") == 0
        state.write("first", 2)
    assert state.round("first") == 2
    assert state.round("other") == 0


def test_gate_red_baseline_stays_unverified_and_claude_fails_open(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    output = tmp_path / "data"
    code = repo / "refunds.py"
    code.write_text("def total(cents):\n    return cents\n")
    (repo / "test_refunds.py").write_text(
        "from refunds import total\n\ndef test_total():\n    assert total(10) == 10\n"
    )
    for command in (
        ("init", "--quiet"),
        ("add", "."),
        (
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "Fixture",
        ),
    ):
        subprocess.run(["git", "-C", str(repo), *command], check=True)
    code.write_text("def total(cents):\n    return cents + 1\n")

    digest = sandbox.snapshot(repo, tmp_path / "reviewed")
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    monkeypatch.setattr(sandbox, "_isolation", lambda _: None)
    monkeypatch.chdir(repo)
    monkeypatch.setenv("ANDON_DATA_DIR", str(output))
    monkeypatch.setenv("ANDON_INFERENCE_MODE", "mock")

    runner = CliRunner()
    result = runner.invoke(app, ["gate"])
    assert result.exit_code == 4, result.output
    assert "Baseline tests failed" in result.output
    result = runner.invoke(app, ["gate", "--hook", "claude"], input='{"stop_hook_active":false}')
    assert result.exit_code == 0
    assert "Baseline tests failed" in result.output
    receipts = [json.loads(path.read_text()) for path in (output / "receipts").glob("*.json")]
    assert len(receipts) == 2
    assert all(receipt["verdict"] == "unverified" for receipt in receipts)
    assert all(receipt["metrics"]["valid"] == 0 for receipt in receipts)


def test_gate_persists_round_and_escalates_with_a_survivor(tmp_path, monkeypatch):
    repo = tmp_path / "checkout_demo"
    repo.mkdir()
    checkout = repo / "checkout"
    checkout.mkdir()
    source = checkout / "refunds.py"
    source.write_text("def refund(cents):\n    return cents\n")
    (repo / "test_refund.py").write_text(
        "from checkout.refunds import refund\n\ndef test_refund():\n    assert refund(1) > 0\n"
    )
    for command in (
        ("init", "--quiet"),
        ("add", "."),
        (
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "Fixture",
        ),
    ):
        subprocess.run(["git", "-C", str(repo), *command], check=True)
    source.write_text("def refund(cents):\n    return cents + 1\n")
    (repo / "mutation_catalog.json").write_text(
        json.dumps(
            [
                {
                    "file": "checkout/refunds.py",
                    "original": "    return cents + 1\n",
                    "replacement": "    return cents + 2\n",
                    "rationale": "A refund includes an extra cent.",
                    "style": "arithmetic",
                }
            ]
        )
    )
    output = tmp_path / "data"
    digest = sandbox.snapshot(repo, tmp_path / "reviewed")
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    monkeypatch.setattr(sandbox, "_isolation", lambda _: None)
    monkeypatch.chdir(repo)
    monkeypatch.setenv("ANDON_DATA_DIR", str(output))
    monkeypatch.setenv("ANDON_INFERENCE_MODE", "mock")
    monkeypatch.setenv("ANDON_MAX_ROUNDS", "1")

    runner = CliRunner()
    result = runner.invoke(app, ["gate", "--hook", "claude"], input='{"stop_hook_active":false}')
    assert result.exit_code == 2, result.output
    assert "A refund includes an extra cent." in result.output
    result = runner.invoke(app, ["gate", "--hook", "claude"], input='{"stop_hook_active":true}')
    assert result.exit_code == 0, result.output
    assert "Ask a human" in result.output
    receipts = [json.loads(path.read_text()) for path in (output / "receipts").glob("*.json")]
    assert {receipt["verdict"] for receipt in receipts} == {"cord", "escalate"}
    assert {receipt["round"] for receipt in receipts} == {1}
    assert source.read_text() == "def refund(cents):\n    return cents + 1\n"


async def test_gate_needs_mutations_for_changed_statements_and_reports_deletions(
    tmp_path,
    monkeypatch,
):
    from andon import gate
    from andon.config import Settings
    from andon.coverage_map import CoverageResult
    from andon.diff import DiffScope
    from andon.models import Hunk, Metrics, Mutant, Verdict
    from andon.swarm.engine import SwarmResult

    lines = "    if cents > 1:\n        return cents\n"
    mutant = Mutant(
        id="m_1",
        style="boundary",
        generation=1,
        file="x.py",
        line_start=2,
        line_end=3,
        original=lines,
        replacement=lines.replace("> 1", "> 2"),
        rationale="Boundary",
        status="killed",
    )
    hunks = [Hunk(file="x.py", start=2, end=3, text=lines)]
    covered = CoverageResult(
        ok=True,
        statement_by_line={("x.py", 2): 2, ("x.py", 3): 3},
    )

    async def coverage(*_args):
        return covered

    async def swarm(*_args, **_kwargs):
        return SwarmResult(mutants=[mutant], metrics=Metrics(valid=1, killed=1))

    async def scope(*_args):
        return DiffScope(hunks, deleted)

    monkeypatch.setattr(gate, "collect_coverage", coverage)
    monkeypatch.setattr(gate, "inspect_swarm", swarm)
    monkeypatch.setattr(gate, "read_scope", scope)

    deleted = []
    settings = Settings(data_dir=tmp_path)
    result, _ = await gate.run_inspection(tmp_path, "HEAD", "fixture", settings)
    assert result.verdict == Verdict.UNVERIFIED
    assert result.unmutated == ["x.py:3"]

    deleted.append("old.py:2-3")
    covered.statement_by_line.pop(("x.py", 3))
    result, _ = await gate.run_inspection(tmp_path, "HEAD", "fixture", settings)
    assert result.verdict == Verdict.UNVERIFIED
    assert result.deleted == ["old.py:2-3"]


async def test_interruption_writes_unverified_receipt(tmp_path, monkeypatch):
    import asyncio

    import pytest

    from andon import gate
    from andon.config import Settings
    from andon.diff import DiffScope
    from andon.models import Hunk

    entered = asyncio.Event()

    async def scope(*_args):
        return DiffScope([Hunk(file="x.py", start=1, end=1, text="amount = 2\n")], [])

    async def coverage(*_args):
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(gate, "read_scope", scope)
    monkeypatch.setattr(gate, "collect_coverage", coverage)
    settings = Settings(data_dir=tmp_path)
    inspection = asyncio.create_task(gate.run_inspection(tmp_path, "HEAD", "fixture", settings))
    await asyncio.wait_for(entered.wait(), 2)
    inspection.cancel()
    with pytest.raises(asyncio.CancelledError):
        await inspection
    receipt = json.loads(next((tmp_path / "receipts").glob("*.json")).read_text())
    assert receipt["verdict"] == "unverified"
    assert "interrupted" in receipt["message"]


async def test_live_sandbox_preflight_blocks_coverage_and_inference(tmp_path, monkeypatch):
    from andon import gate
    from andon.config import Settings
    from andon.diff import DiffScope
    from andon.models import Hunk, Verdict

    async def scope(*_args):
        return DiffScope([Hunk(file="x.py", start=1, end=1, text="amount = 2\n")], [])

    async def unavailable(_settings):
        raise RuntimeError("The test sandbox is unavailable")

    async def unexpected(*_args, **_kwargs):
        raise AssertionError("Coverage and inference must await sandbox readiness")

    monkeypatch.setattr(gate, "read_scope", scope)
    monkeypatch.setattr(gate.sandbox, "sandbox_ready", unavailable)
    monkeypatch.setattr(gate, "collect_coverage", unexpected)
    monkeypatch.setattr(gate, "inspect_swarm", unexpected)
    settings = Settings(data_dir=tmp_path, inference_mode="live")
    result, _ = await gate.run_inspection(tmp_path, "HEAD", "fixture", settings)
    assert result.verdict == Verdict.UNVERIFIED
    assert result.metrics.model_calls == 0
    assert "sandbox is unavailable" in result.message
