"""Write inspection receipts for readers and tooling."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from andon.events import check_run_id
from andon.models import InspectionResult


def _write(path: Path, content: str) -> None:
    with NamedTemporaryFile(dir=path.parent, encoding="utf-8", mode="w", delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(content)
            handle.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def _markdown(result: InspectionResult) -> str:
    metrics = result.metrics.model_dump(exclude={"phase_ms", "inference_requests"})
    lines = [
        f"# Inspection receipt {result.run_id}",
        "",
        f"**Verdict** {result.verdict.value}",
        f"**Inference mode** {result.inference_mode}",
        f"**Rework round** {result.round}",
        "",
    ]
    if result.message:
        lines.extend([result.message, ""])
    lines.extend(["## Metrics", "", "| Metric | Value |", "| --- | --- |"])
    for key, value in metrics.items():
        display = "Unavailable" if value is None else str(value)
        lines.append(f"| {key} | {display} |")
    if result.metrics.phase_ms:
        lines.extend(["", "## Phase timings", "", "| Phase | Milliseconds |", "| --- | --- |"])
        for phase, timing in sorted(result.metrics.phase_ms.items()):
            lines.append(f"| {phase} | {timing:.2f} |")
    if result.survivors:
        lines.extend(["", "## Surviving mutations", ""])
        for mutant in result.survivors:
            location = f"{mutant.file} lines {mutant.line_start}–{mutant.line_end}"
            lines.append(f"- {location} ({mutant.style.value}). {mutant.rationale}")
    if result.orders:
        lines.extend(["", "## Rework orders", ""])
        lines.extend(f"{number}. {order}" for number, order in enumerate(result.orders, 1))
    if result.uncovered:
        lines.extend(["", "## Uncovered lines", ""])
        lines.extend(f"- {line}" for line in result.uncovered)
    if result.unmutated:
        lines.extend(["", "## Changed statements without evaluated mutations", ""])
        lines.extend(f"- {line}" for line in result.unmutated)
    if result.deleted:
        lines.extend(["", "## Deletions requiring review", ""])
        lines.extend(f"- {line}" for line in result.deleted)
    if result.replacements:
        lines.extend(["", "## Replaced lines in the base revision", ""])
        lines.extend(f"- {line}" for line in result.replacements)
    return "\n".join(lines) + "\n"


def write_receipt(data_dir: Path, result: InspectionResult) -> tuple[Path, Path]:
    directory = Path(data_dir) / "receipts"
    run_id = check_run_id(result.run_id)
    directory.mkdir(parents=True, exist_ok=True)
    markdown = directory / f"{run_id}.md"
    structured = directory / f"{run_id}.json"
    _write(markdown, _markdown(result))
    _write(structured, result.model_dump_json(indent=2) + "\n")
    return markdown, structured
