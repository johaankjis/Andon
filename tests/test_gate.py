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
