import asyncio
import fcntl
import json
import os
import subprocess
from contextlib import contextmanager
from difflib import SequenceMatcher
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from uuid import uuid4

from andon import sandbox
from andon.config import Settings
from andon.coverage_map import collect_coverage
from andon.diff import read_scope, source_lines
from andon.events import EventLog, check_run_id
from andon.models import InspectionResult, Metrics, Mutant, MutantStatus, Verdict
from andon.receipt import write_receipt
from andon.swarm.engine import inspect_swarm


def task_intent(repo: Path, explicit: str, settings: Settings) -> str:
    if explicit.strip():
        return explicit.strip()
    task_file = repo / ".andon" / "task.md"
    if task_file.is_file() and (intent := task_file.read_text().strip()):
        return intent
    commit = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-C", str(repo), "log", "-1", "--format=%B"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return commit.stdout.strip() or settings.task.strip()


class GateState:
    def __init__(self, root: Path):
        self.root = root
        self.path = root / "state.json"

    @contextmanager
    def acquire(self):
        self.root.mkdir(parents=True, exist_ok=True)
        with (self.root / "gate.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    def _read(self, key: str) -> dict:
        if not self.path.exists():
            return {}
        state = json.loads(self.path.read_text())
        if not isinstance(state, dict):
            raise TypeError("Invalid gate state")
        return state if state.get("key") == key else {}

    def round(self, key: str) -> int:
        value = self._read(key).get("round", 0)
        if not isinstance(value, int) or value < 0:
            raise ValueError("Invalid gate round state")
        return value

    def prior_receipt(self, key: str) -> Path | None:
        run_id = self._read(key).get("run_id")
        if not run_id:
            return None
        path = self.root / "receipts" / f"{check_run_id(run_id)}.json"
        return path if path.is_file() else None

    def write(self, key: str, round_number: int, run_id: str | None = None) -> None:
        with NamedTemporaryFile(mode="w", dir=self.root, delete=False) as temporary:
            json.dump({"key": key, "round": round_number, "run_id": run_id}, temporary)
        try:
            os.replace(temporary.name, self.path)
        finally:
            Path(temporary.name).unlink(missing_ok=True)


def unmutated_statements(
    statement_by_line: dict[tuple[str, int], int],
    mutants: list[Mutant],
) -> list[str]:
    changed_statements = {(file, statement) for (file, _), statement in statement_by_line.items()}
    for mutant in mutants:
        if mutant.status not in (MutantStatus.KILLED, MutantStatus.SURVIVED):
            continue
        original = source_lines(mutant.original)
        replacement = source_lines(mutant.replacement)
        for kind, start, end, _, _ in SequenceMatcher(
            None, original, replacement, autojunk=False
        ).get_opcodes():
            if kind == "equal":
                continue
            # An insertion changes behavior at its insertion point within the original span.
            affected = range(start, end) if start < end else [min(start, len(original) - 1)]
            for offset in affected:
                key = mutant.file, mutant.line_start + offset
                statement = statement_by_line.get(key)
                if statement is not None:
                    changed_statements.discard((mutant.file, statement))
    return [f"{file}:{line}" for file, line in sorted(changed_statements)]


async def run_inspection(
    repo: Path,
    base: str,
    task: str,
    settings: Settings,
    *,
    ultra: bool = True,
    round_number: int = 0,
    skip_empty: bool = False,
    force_escalate: bool = False,
) -> tuple[InspectionResult, Path]:
    repo = repo.resolve()
    started = perf_counter()
    run_id = f"r_{uuid4().hex[:16]}"
    log = EventLog(settings.data_dir)
    phases: dict[str, float] = {}
    result = InspectionResult(
        run_id=run_id,
        verdict=Verdict.UNVERIFIED,
        inference_mode=settings.inference_mode,
        metrics=Metrics(),
        round=round_number,
    )

    async def emit(event_type: str, data: dict) -> None:
        begin = perf_counter()
        await log.emit(run_id, event_type, data)
        phases["event_emission"] = phases.get("event_emission", 0) + (perf_counter() - begin) * 1000

    diff_error = None
    began = perf_counter()
    try:
        scope = await read_scope(repo, base)
        hunks = [hunk for hunk in scope.hunks if hunk.file.endswith(".py")]
        result.deleted = [
            line
            for line in scope.deleted
            if line.endswith(".py") or line.rpartition(":")[0].endswith(".py")
        ]
        result.replacements = [
            line for line in scope.replacements if line.rpartition(":")[0].endswith(".py")
        ]
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        diff_error = exc
        hunks = []
    phases["diff"] = (perf_counter() - began) * 1000
    await emit(
        "run.started",
        {
            "repo": repo.name,
            "base": base,
            "task": task,
            "ultra": ultra,
            "changed_lines": sum(h.end - h.start + 1 for h in hunks),
            "inference_mode": settings.inference_mode,
            "hunks": [h.model_dump(mode="json") for h in hunks],
        },
    )

    async def stage(name: str) -> None:
        await emit("ticket.stage", {"ticket_id": run_id, "stage": name})

    interrupted = False
    await stage("intake")
    try:
        if diff_error is not None:
            raise diff_error
        await stage("assembly")
        if force_escalate:
            result.verdict = Verdict.ESCALATE
            result.message = "The rework limit was reached. Ask a human to review this change."
        elif not hunks:
            if result.deleted:
                result.message = "Deleted Python lines require explicit review."
            elif skip_empty:
                result.message = "No changed Python lines to inspect. Gate skipped."
            else:
                result.message = "No changed Python lines were available to inspect."
        else:
            await stage("inspection")
            if settings.inference_mode == "live":
                image = await sandbox.sandbox_ready(settings)
                settings = settings.model_copy(update={"sandbox_image": image})
            began = perf_counter()
            coverage = await collect_coverage(repo, hunks, settings)
            phases["coverage"] = (perf_counter() - began) * 1000
            phases.update(coverage.timings)
            if not coverage.ok:
                result.message = coverage.message or "Baseline verification failed."
            else:
                result.uncovered = coverage.uncovered
                began = perf_counter()
                previous = None
                if settings.recheck_receipt:
                    previous = InspectionResult.model_validate_json(
                        settings.recheck_receipt.read_bytes()
                    )
                swarm = await inspect_swarm(
                    repo,
                    hunks,
                    coverage,
                    task,
                    settings,
                    ultra=ultra,
                    emit=emit,
                    recheck=tuple(previous.survivors) if previous else (),
                )
                phases["generation_orchestration"] = (perf_counter() - began) * 1000
                result.metrics = swarm.metrics
                result.unmutated = unmutated_statements(coverage.statement_by_line, swarm.mutants)
                result.survivors = [
                    mutant for mutant in swarm.mutants if mutant.status == MutantStatus.SURVIVED
                ]
                result.orders = swarm.orders
                if result.survivors:
                    result.verdict = (
                        Verdict.ESCALATE if round_number >= settings.max_rounds else Verdict.CORD
                    )
                    if result.verdict == Verdict.CORD:
                        result.round += 1
                    result.message = swarm.message
                    if result.verdict == Verdict.ESCALATE:
                        escalation = (
                            "The rework limit was reached. Ask a human to review this change."
                        )
                        result.message = " ".join(filter(None, (escalation, result.message)))
                    await emit(
                        "cord.pulled",
                        {
                            "survivor_ids": [item.id for item in result.survivors],
                            "round": result.round,
                        },
                    )
                    await emit("rework.sent", {"orders": result.orders})
                elif swarm.message:
                    result.message = swarm.message
                elif result.uncovered:
                    result.message = "Changed executable lines are uncovered by the baseline tests."
                elif result.metrics.valid == 0:
                    result.message = "No valid mutants were evaluated."
                elif result.deleted:
                    result.message = "Deleted Python lines require explicit review."
                elif result.unmutated:
                    result.message = "Changed executable statements lack evaluated mutations."
                else:
                    result.verdict = Verdict.PASS
    except asyncio.CancelledError:
        interrupted = True
        result.verdict = Verdict.UNVERIFIED
        result.message = "Inspection interrupted before verification completed."
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        result.verdict = Verdict.UNVERIFIED
        result.message = str(exc)

    match result.verdict:
        case Verdict.PASS:
            await stage("shipped")
        case Verdict.CORD:
            await stage("rework")
        case Verdict.ESCALATE:
            await stage("escalated")

    result.metrics.phase_ms.update(phases)
    result.metrics.wall_ms = (perf_counter() - started) * 1000
    md, receipt_json = await asyncio.to_thread(write_receipt, settings.data_dir, result)
    await emit(
        "run.finished",
        {
            "verdict": result.verdict.value,
            "metrics": result.metrics.model_dump(mode="json"),
            "uncovered": result.uncovered,
            "unmutated": result.unmutated,
            "deleted": result.deleted,
            "replacements": result.replacements,
            "message": result.message,
        },
    )
    await emit(
        "receipt.ready",
        {
            "path_md": str(md.relative_to(settings.data_dir)),
            "path_json": str(receipt_json.relative_to(settings.data_dir)),
        },
    )
    if interrupted:
        raise asyncio.CancelledError
    return result, md
