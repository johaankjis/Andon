from pathlib import Path

from typer.testing import CliRunner

from andon.cli import app
from andon.config import Settings
from andon.models import InspectionResult, Metrics, Verdict


def test_help_lists_public_commands():
    outcome = CliRunner().invoke(app, ["--help"])
    assert outcome.exit_code == 0
    for command in ("run", "gate", "serve", "replay"):
        assert command in outcome.output


def test_report_exit_codes(capsys):
    from andon.cli import report

    result = InspectionResult(
        run_id="fixture",
        verdict=Verdict.CORD,
        inference_mode="mock",
        metrics=Metrics(),
        orders=["Cover the maximum refund."],
    )
    assert report(result, Path("receipt.md")) == 1
    assert report(result, Path("receipt.md"), hook=True) == 2
    assert "Cover the maximum refund." in capsys.readouterr().err
    result.verdict = Verdict.ESCALATE
    assert report(result, Path("receipt.md")) == 3
    assert report(result, Path("receipt.md"), hook=True) == 0
    result.verdict = Verdict.UNVERIFIED
    assert report(result, Path("receipt.md")) == 4
    assert report(result, Path("receipt.md"), hook=True) == 0


def test_event_store_can_be_shared_by_commands(monkeypatch, tmp_path):
    monkeypatch.setenv("ANDON_DATA_DIR", str(tmp_path))
    assert Settings(_env_file=None).data_dir == tmp_path
