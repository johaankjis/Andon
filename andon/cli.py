import asyncio
import json
import subprocess
import sys
from pathlib import Path
from typing import Annotated

import typer
import uvicorn

from andon.config import Settings
from andon.models import Verdict

app = typer.Typer(no_args_is_help=True)


def report(result, receipt: Path, hook: bool = False) -> int:
    typer.echo(str(receipt))
    if result.message:
        typer.echo(result.message, err=True)
    for order in result.orders:
        typer.echo(order, err=True)
    if result.verdict == Verdict.UNVERIFIED:
        return 0 if hook else 4
    if result.verdict == Verdict.ESCALATE:
        return 0 if hook else 3
    if result.verdict == Verdict.CORD:
        return 2 if hook else 1
    return 0


@app.command()
def run(
    repo: Annotated[Path, typer.Option(exists=True, file_okay=False)],
    base: Annotated[str, typer.Option()],
    task: Annotated[str, typer.Option()] = "",
    no_ultra: Annotated[bool, typer.Option("--no-ultra")] = False,
):
    """Inspect Python changes against a Git base."""
    from andon.gate import run_inspection, task_intent

    try:
        settings = Settings()
        result, receipt = asyncio.run(
            run_inspection(
                repo,
                base,
                task_intent(repo, task, settings),
                settings,
                ultra=not no_ultra,
            )
        )
    except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        typer.echo(f"Inspection infrastructure error: {exc}", err=True)
        raise typer.Exit(4) from exc
    raise typer.Exit(report(result, receipt))


@app.command()
def gate(hook: Annotated[str | None, typer.Option()] = None):
    """Inspect the working tree and track builder rework rounds."""
    from andon.gate import GateState, run_inspection, task_intent

    if hook not in (None, "claude"):
        raise typer.BadParameter("Only the claude hook is supported.", param_hint="hook")
    claude = hook == "claude"
    try:
        settings = Settings()
        payload = json.load(sys.stdin) if claude else {}
        if not isinstance(payload, dict):
            raise TypeError("Expected a Claude Code hook JSON object")
        repo = Path.cwd()
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, timeout=5).strip()
        has_changes = subprocess.check_output(
            [
                "git",
                "-c",
                "core.fsmonitor=false",
                "status",
                "--porcelain",
                "--untracked-files=normal",
            ],
            text=True,
            timeout=5,
        ).strip()
        if not has_changes:
            return
        intent = task_intent(repo, "", settings)
        key = f"{repo}:{head}:{intent}"
        state = GateState(settings.data_dir)
        with state.acquire():
            round_number = state.round(key)
            if settings.recheck_receipt is None:
                settings.recheck_receipt = state.prior_receipt(key)
            result, receipt = asyncio.run(
                run_inspection(
                    repo,
                    "HEAD",
                    intent,
                    settings,
                    round_number=round_number,
                    skip_empty=True,
                    force_escalate=payload.get("stop_hook_active") is True
                    and round_number >= settings.max_rounds
                    and round_number > 0,
                )
            )
            if result.verdict == Verdict.PASS:
                state.write(key, 0)
            elif result.verdict == Verdict.CORD:
                state.write(key, result.round, result.run_id)
    except (OSError, ValueError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        typer.echo(f"Gate unverified: {exc}", err=True)
        raise typer.Exit(0 if claude else 4) from exc
    raise typer.Exit(report(result, receipt, hook=claude))


@app.command()
def serve(port: Annotated[int, typer.Option(min=1, max=65535)] = 8787):
    """Start the local event API."""
    from andon.server import create_app

    uvicorn.run(create_app(Settings().data_dir), host="127.0.0.1", port=port)


@app.command()
def replay(
    file: Annotated[Path, typer.Argument(exists=True, dir_okay=False)],
    speed: Annotated[float, typer.Option(min=0.01)] = 1.0,
):
    """Replay a recorded event log into the local event store."""
    from andon.events import EventLog

    log = EventLog(Settings().data_dir)
    asyncio.run(log.replay(file, speed=speed))
