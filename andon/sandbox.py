"""Validate scoped business mutations and run pytest in disposable workspaces."""

import ast
import asyncio
import hashlib
import json
import math
import os
import shutil
import signal
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from andon.config import Settings
from andon.diff import decode_source, source_file, source_lines
from andon.models import Hunk, Mutant, MutantStatus

# Each digest covers the complete runnable demo snapshot, including its mutation catalog.
_REVIEWED_DEMO_SHA256: frozenset[str] = frozenset(
    {
        "ec9aca988c533814a3687d501aae1ce1ecd860fe43f5bcf81458ccb224f0fb28",
        "cd3666d4945392e1263900da0e944ea3e497088ead837ef5cf7e4f696bce1ef8",
    }
)
_IGNORED = {
    ".git",
    ".andon",
    ".venv",
    ".tox",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "__pycache__",
    "node_modules",
    ".DS_Store",
}
_MAX_SNAPSHOT_BYTES = 32 * 1024 * 1024
_MAX_SNAPSHOT_ENTRIES = 4096
_CATALOG_FILE = "mutation_catalog.json"
_DEMO_FILES = {"checkout/discounts.py", "checkout/orders.py", "checkout/refunds.py"}
# The runner records pytest's original node IDs, including parametrization.
_RUNNER = """
import json
import sys
from pathlib import Path

import pytest

class Reports:
    def __init__(self):
        self.tests = []
        self.collection_errors = 0
    def pytest_runtest_logreport(self, report):
        self.tests.append((report.nodeid, report.when, report.outcome, hasattr(report, 'wasxfail')))
    def pytest_collectreport(self, report):
        self.collection_errors += int(report.failed)

destination = Path(sys.argv[1])
reports = Reports()
sys.path.insert(0, str(Path.cwd()))
code = pytest.main(sys.argv[2:], plugins=[reports])
destination.write_text(json.dumps([reports.collection_errors, reports.tests]), encoding='utf-8')
sys.exit(code)
"""


def _patched_source(repo: Path, mutant: Mutant) -> tuple[str, str]:
    if not mutant.file.endswith(".py"):
        raise ValueError("Only Python source can be mutated")
    path = source_file(repo, mutant.file)
    source, encoding = decode_source(mutant.file, path.read_bytes())
    lines = source_lines(source)
    start, end = mutant.line_start - 1, mutant.line_end
    if end > len(lines) or "".join(lines[start:end]) != mutant.original:
        raise ValueError("Original does not exactly match the specified lines")
    first = source.find(mutant.original)
    if not mutant.original or source.find(mutant.original, first + 1) >= 0:
        raise ValueError("Original must occur exactly once")
    if mutant.original == mutant.replacement:
        raise ValueError("Replacement is identical to original")
    if end < len(lines) and mutant.replacement and not mutant.replacement.endswith(("\n", "\r")):
        raise ValueError("Replacement must preserve the boundary with the following line")
    patched = "".join(lines[:start]) + mutant.replacement + "".join(lines[end:])
    try:
        ast.parse(patched, filename=mutant.file)
        patched.encode(encoding)
    except (SyntaxError, UnicodeError, ValueError) as exc:
        raise ValueError("Replacement produces invalid Python source") from exc
    return patched, encoding


def validate_mutant(repo: Path, hunks: list[Hunk], mutant: Mutant) -> str:
    for hunk in hunks:
        if (
            hunk.file != mutant.file
            or not hunk.start <= mutant.line_start <= mutant.line_end <= hunk.end
        ):
            continue
        snippet = source_lines(hunk.text)[
            mutant.line_start - hunk.start : mutant.line_end - hunk.start + 1
        ]
        if "".join(snippet) == mutant.original:
            try:
                return _patched_source(Path(repo).resolve(), mutant)[0]
            except (OSError, SyntaxError) as exc:
                raise ValueError("Could not read Python source") from exc
    raise ValueError("Mutation is outside the changed hunk or the hunk is stale")


def snapshot(repo: Path, target: Path) -> str:
    """Copy regular files and compute the SHA-256 of their sorted path/digest manifest."""
    manifest: dict[str, str] = {}
    total_size = entries = 0

    def copy_tree(source: Path, destination: Path) -> None:
        nonlocal total_size, entries
        destination.mkdir()
        for entry in source.iterdir():
            if (
                entry.name in _IGNORED
                or entry.name.startswith((".env", ".coverage"))
                or entry.suffix in {".pyc", ".pyo"}
            ):
                continue
            entries += 1
            if entries > _MAX_SNAPSHOT_ENTRIES:
                raise ValueError("Repository snapshot has too many entries")
            mode = entry.lstat().st_mode
            output = destination / entry.name
            if stat.S_ISDIR(mode):
                copy_tree(entry, output)
                continue
            if not stat.S_ISREG(mode):
                raise ValueError(f"Unsupported workspace entry: {entry.relative_to(repo)}")
            with os.fdopen(
                os.open(entry, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
            ) as file:
                remaining = _MAX_SNAPSHOT_BYTES - total_size
                if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                    raise ValueError(f"Unsupported workspace entry: {entry.relative_to(repo)}")
                data = file.read(remaining + 1)
            total_size += len(data)
            if total_size > _MAX_SNAPSHOT_BYTES:
                raise ValueError("Repository snapshot exceeds the size limit")
            output.write_bytes(data)
            manifest[entry.relative_to(repo).as_posix()] = hashlib.sha256(data).hexdigest()

    copy_tree(repo, target)
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def trusted_demo(digest: str) -> bool:
    configured = os.environ.get("ANDON_REVIEWED_DEMO_SHA256", "")
    return digest in _REVIEWED_DEMO_SHA256 or digest in {
        entry.strip().lower() for entry in configured.split(",")
    }


def _catalog_match(repo: Path, mutant: Mutant) -> bool:
    if mutant.file not in _DEMO_FILES:
        return False
    entries = json.loads((repo / _CATALOG_FILE).read_bytes())
    if not isinstance(entries, list):
        return False
    fields = mutant.model_dump(include={"file", "original", "replacement", "rationale", "style"})
    return any(
        isinstance(item, dict) and all(item.get(key) == value for key, value in fields.items())
        for item in entries
    )


@dataclass
class TestRun:
    passed: set[str]
    failed: set[str]
    message: str = ""


def _test_result(outcomes: Path, exit_code: int, selected: list[str]) -> TestRun:
    if exit_code == 5:
        return TestRun(set(), set(), "Pytest found no tests")
    if exit_code not in (0, 1):
        return TestRun(set(), set(), f"Pytest infrastructure failed (exit {exit_code})")
    if not outcomes.is_file():
        return TestRun(set(), set(), "Pytest produced no test reports")
    collection_errors, reports = json.loads(outcomes.read_bytes())
    if collection_errors or any(
        phase != "call" and outcome == "failed" for _, phase, outcome, _ in reports
    ):
        return TestRun(set(), set(), "Pytest collection, setup or teardown failed")
    passed = {
        node
        for node, phase, outcome, xfail in reports
        if phase == "call" and outcome == "passed" and not xfail
    }
    failed = {
        node
        for node, phase, outcome, xfail in reports
        if phase == "call" and outcome == "failed" and not xfail
    }
    if bool(failed) != (exit_code == 1):
        return TestRun(set(), set(), "Pytest exit code did not match its test reports")
    if selected and (failed - set(selected) or (not failed and passed != set(selected))):
        return TestRun(set(), set(), "Selected tests did not produce the expected test reports")
    if not passed and not failed:
        return TestRun(set(), set(), "Pytest ran no passing or failing tests")
    return TestRun(passed, failed)


def _isolation(workspace: Path) -> tuple[list[str], Path] | None:
    executable = shutil.which("bwrap", path=os.defpath)
    if not executable:
        return None
    args = [
        executable,
        "--unshare-all",
        "--die-with-parent",
        "--new-session",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
    ]
    locations = [
        Path("/usr"),
        Path("/bin"),
        Path("/lib"),
        Path("/lib64"),
        Path(sys.prefix),
        Path(sys.base_prefix),
    ]
    mounted: list[Path] = []
    for location in locations:
        if location.exists() and not any(location.is_relative_to(parent) for parent in mounted):
            args.extend(["--ro-bind", str(location), str(location)])
            mounted.append(location)
    work = Path("/work")
    args.extend(["--bind", str(workspace), str(work), "--chdir", str(work / "source"), "--"])
    return args, work


async def run_pytest(
    workspace: Path,
    digest: str,
    timeout: float,
    *,
    tests: list[str] | None = None,
    coverage: bool = False,
    timings: dict[str, float] | None = None,
) -> TestRun:
    """Run a bounded subprocess with no inherited credentials or pytest plugins."""
    limiter = shutil.which("prlimit", path=os.defpath)
    isolated = _isolation(workspace)
    if not limiter or (isolated is None and not trusted_demo(digest)):
        return TestRun(set(), set(), "No usable isolation or SHA-reviewed demo snapshot")
    prefix, work = isolated if isolated is not None else ([], workspace)
    (workspace / "home").mkdir()
    env = {
        "HOME": str(work / "home"),
        "PATH": os.defpath,
        "LANG": "C.UTF-8",
        "TMPDIR": str(work / "home"),
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "COVERAGE_FILE": str(work / "coverage"),
    }
    options = ["-q", "-p", "no:cacheprovider", "-o", "addopts=", "--basetemp", str(work / "tmp")]
    if coverage:
        # Use the Python tracer so repeated calls retain each test's dynamic context.
        (workspace / "coverage.ini").write_text(
            "[run]\nrelative_files = True\ntimid = True\n",
            encoding="utf-8",
        )
        options.extend(
            [
                "-p",
                "pytest_cov.plugin",
                "--cov",
                "--cov-context=test",
                f"--cov-config={work / 'coverage.ini'}",
                "--cov-report=",
            ]
        )
    options.extend(["--", *(tests or [])])
    limits = [
        limiter,
        f"--cpu={math.ceil(timeout) + 1}",
        "--as=1073741824",
        "--fsize=16777216",
        "--nofile=256",
        "--core=0",
        "--",
    ]
    preparing = perf_counter()
    process = await asyncio.create_subprocess_exec(
        *limits,
        *prefix,
        sys.executable,
        "-I",
        "-B",
        "-c",
        _RUNNER,
        str(work / "reports"),
        *options,
        cwd=workspace / "source",
        env=env,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    launched = perf_counter()
    if timings is not None:
        timings["test_process_startup"] = (launched - preparing) * 1000
    try:
        await asyncio.wait_for(process.wait(), timeout)
    except TimeoutError:
        return TestRun(set(), set(), "Pytest exceeded its wall time limit")
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        await process.wait()
        if timings is not None:
            timings["pytest_execution"] = (perf_counter() - launched) * 1000
    return _test_result(workspace / "reports", process.returncode, tests or [])


async def evaluate_mutant(
    repo: Path,
    mutant: Mutant,
    patched: str,
    tests: list[str],
    settings: Settings,
    *,
    reviewed: bool = False,
    timings: dict[str, float] | None = None,
) -> Mutant:
    started = perf_counter()
    status = MutantStatus.ERROR
    killed_by: list[str] = []
    # Only reviewed business mutations enter execution, even on isolated hosts.
    if reviewed and tests:
        try:
            with TemporaryDirectory(prefix="andon-mutant-") as directory:
                workspace = Path(directory).resolve()
                source = workspace / "source"
                copying = perf_counter()
                digest = await asyncio.to_thread(snapshot, Path(repo).resolve(), source)
                if timings is not None:
                    timings["sandbox_initialization"] = (perf_counter() - copying) * 1000
                if trusted_demo(digest) and _catalog_match(source, mutant):
                    expected, encoding = _patched_source(source, mutant)
                    if expected == patched:
                        (source / mutant.file).write_bytes(expected.encode(encoding))
                        selected = list(dict.fromkeys(tests))
                        for node in selected:
                            filename, separator, _ = node.partition("::")
                            if not separator or not filename.endswith(".py"):
                                raise ValueError("Expected a pytest test node ID")
                            source_file(source, filename)
                        result = await run_pytest(
                            workspace,
                            digest,
                            settings.test_timeout_s,
                            tests=selected,
                            timings=timings,
                        )
                        if not result.message:
                            status = MutantStatus.KILLED if result.failed else MutantStatus.SURVIVED
                            killed_by = [node for node in selected if node in result.failed]
        except (OSError, ValueError, SyntaxError, subprocess.SubprocessError):
            pass
    return mutant.model_copy(
        update={
            "status": status,
            "killed_by": killed_by,
            "latency_ms": (perf_counter() - started) * 1000,
        }
    )
