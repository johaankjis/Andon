"""Verify the baseline and map changed executable lines to passing pytest tests."""

import asyncio
import hashlib
import json
import os
import sys
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import perf_counter

from coverage import CoverageData
from coverage.exceptions import CoverageException
from coverage.parser import PythonParser
from pydantic import BaseModel, ValidationError

from andon.config import Settings
from andon.diff import decode_source, source_file, source_lines
from andon.models import Hunk
from andon.sandbox import run_pytest, snapshot_workspace, trusted_demo


@dataclass
class CoverageResult:
    tests_by_line: dict[tuple[str, int], list[str]] = field(default_factory=dict)
    uncovered: list[str] = field(default_factory=list)
    ok: bool = False
    message: str = ""
    timings: dict[str, float] = field(default_factory=dict, compare=False)
    reviewed_catalog: bytes | None = field(default=None, compare=False, repr=False)
    snapshot_digest: str | None = field(default=None, compare=False)
    statement_by_line: dict[tuple[str, int], int] = field(default_factory=dict, compare=False)


class _CacheEntry(BaseModel):
    tests_by_file: dict[str, dict[int, list[str]]]
    uncovered: list[str]

    def result(self) -> CoverageResult:
        return CoverageResult(
            tests_by_line={
                (file, line): tests
                for file, lines in self.tests_by_file.items()
                for line, tests in lines.items()
            },
            uncovered=self.uncovered,
            ok=True,
        )


def _cache_path(settings: Settings, digest: str, hunks: list[Hunk]) -> Path:
    identity = json.dumps(
        [
            1,
            digest,
            sorted((h.file, h.start, h.end, h.text) for h in hunks),
            sys.version,
            version("pytest"),
            version("pytest-cov"),
            version("coverage"),
        ]
    )
    key = hashlib.sha256(identity.encode()).hexdigest()
    return settings.data_dir / "cache" / f"coverage-{key}.json"


def _cached(path: Path) -> _CacheEntry | None:
    try:
        return _CacheEntry.model_validate_json(path.read_bytes())
    except (OSError, ValidationError):
        return None


def _save(path: Path, entry: _CacheEntry) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            name = Path(handle.name)
            try:
                handle.write(entry.model_dump_json().encode())
                handle.close()
                os.replace(name, path)
            finally:
                name.unlink(missing_ok=True)
    except OSError:
        # The successful measurement is still usable when the cache is unwritable.
        pass


def _changed_statements(root: Path, hunks: list[Hunk]) -> dict[str, dict[int, tuple[int, int]]]:
    parsers: dict[str, PythonParser] = {}
    statements: dict[str, dict[int, tuple[int, int]]] = {}
    for hunk in hunks:
        if not hunk.file.endswith(".py"):
            continue
        if hunk.file not in parsers:
            path = source_file(root, hunk.file)
            text, _ = decode_source(hunk.file, path.read_bytes())
            parser = PythonParser(text=text, filename=hunk.file)
            parser.parse_source()
            parsers[hunk.file] = parser
        parser = parsers[hunk.file]
        lines = source_lines(parser.text)
        if "".join(lines[hunk.start - 1 : hunk.end]) != hunk.text:
            raise ValueError(f"Changed file no longer matches its diff: {hunk.file}")
        statements.setdefault(hunk.file, {}).update(
            (
                line,
                (
                    line if line in parser.raw_statements else parser.first_line(line),
                    parser.first_line(line),
                ),
            )
            for line in range(hunk.start, hunk.end + 1)
            if (
                parser.first_line(line) in parser.statements
                and lines[line - 1].strip()
                and not lines[line - 1].lstrip().startswith("#")
            )
        )
    return statements


def _relative_measurement(filename: str, root: Path) -> str:
    path = Path(filename)
    for source in (root, Path("/work/source")):
        if path.is_relative_to(source):
            return path.relative_to(source).as_posix()
    return path.as_posix()


def _measure(
    coverage_file: Path,
    root: Path,
    changed: dict[str, dict[int, tuple[int, int]]],
    passed: set[str],
) -> _CacheEntry:
    data = CoverageData(basename=str(coverage_file))
    data.read()
    if not data.has_arcs() and not data.measured_files():
        raise ValueError("Baseline pytest produced no coverage measurements")
    test_files = {test.split("::", 1)[0] for test in passed}
    measured = {_relative_measurement(path, root): path for path in data.measured_files()}
    entries: dict[str, dict[int, list[str]]] = {}
    uncovered: list[str] = []
    for file, lines in changed.items():
        if file in test_files or Path(file).name == "conftest.py":
            continue
        contexts = data.contexts_by_lineno(measured[file]) if file in measured else {}
        entries[file] = {}
        for line, (coverage_line, _) in sorted(lines.items()):
            nodes = sorted(
                {
                    context.rpartition("|")[0]
                    for context in contexts.get(coverage_line, [])
                    if context.rpartition("|")[0] in passed
                }
            )
            entries[file][line] = nodes
            if not nodes:
                uncovered.append(f"{file}:{line}")
    return _CacheEntry(tests_by_file=entries, uncovered=sorted(uncovered))


async def collect_coverage(repo: Path, hunks: list[Hunk], settings: Settings) -> CoverageResult:
    timings: dict[str, float] = {}
    live = settings.inference_mode == "live"
    try:
        with TemporaryDirectory(prefix="andon-baseline-") as directory:
            workspace = Path(directory).resolve()
            source = workspace / "source"
            copying = perf_counter()
            digest = await snapshot_workspace(
                Path(repo).resolve(),
                source,
                live=live and settings.sandbox_backend != "reviewed-demo",
            )
            timings["baseline_sandbox_initialization"] = (perf_counter() - copying) * 1000
            catalog_path = source / "mutation_catalog.json"
            catalog = (
                catalog_path.read_bytes()
                if not live and trusted_demo(digest) and catalog_path.is_file()
                else None
            )
            changed = await asyncio.to_thread(_changed_statements, source, hunks)
            # Live coverage always verifies a green baseline in the current isolated executor.
            cache = None if live else _cache_path(settings, digest, hunks)
            prior = None
            if cache is not None:
                lookup = perf_counter()
                prior = await asyncio.to_thread(_cached, cache)
                timings["coverage_cache_lookup"] = (perf_counter() - lookup) * 1000
            if prior is not None:
                result = prior.result()
                result.timings = timings
                result.reviewed_catalog = catalog
                result.statement_by_line = {
                    (file, line): changed[file][line][1] for file, line in result.tests_by_line
                }
                return result
            pytest_timings: dict[str, float] = {}
            baseline = await run_pytest(
                workspace,
                digest,
                settings.baseline_timeout_s,
                coverage=True,
                timings=pytest_timings,
                settings=settings,
            )
            timings.update({f"baseline_{key}": value for key, value in pytest_timings.items()})
            if baseline.message:
                return CoverageResult(message=baseline.message, timings=timings)
            if baseline.failed:
                return CoverageResult(
                    message="Baseline tests failed: " + ", ".join(sorted(baseline.failed)),
                    timings=timings,
                )
            lookup = perf_counter()
            measured = await asyncio.to_thread(
                _measure,
                workspace / "coverage",
                source,
                changed,
                baseline.passed,
            )
            if cache is not None:
                await asyncio.to_thread(_save, cache, measured)
            timings["coverage_context_lookup"] = (perf_counter() - lookup) * 1000
            result = measured.result()
            result.timings = timings
            result.reviewed_catalog = catalog
            result.snapshot_digest = digest
            result.statement_by_line = {
                (file, line): changed[file][line][1] for file, line in result.tests_by_line
            }
            return result
    except (OSError, RuntimeError, ValueError, SyntaxError, CoverageException) as exc:
        return CoverageResult(message=f"Could not verify baseline coverage: {exc}", timings=timings)
