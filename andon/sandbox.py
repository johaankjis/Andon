"""Validate scoped business mutations and run pytest in disposable workspaces."""

import ast
import asyncio
import base64
import csv
import hashlib
import io
import json
import math
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
from collections.abc import Coroutine
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import TypeVar
from uuid import uuid4

from andon.config import Settings
from andon.diff import decode_source, source_file, source_lines
from andon.models import Hunk, Mutant, MutantStatus
from andon.swarm.edits import admit_prior, validate_ast_edit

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
_MAX_REPORT_BYTES = 2 * 1024 * 1024
_MAX_COVERAGE_BYTES = 16 * 1024 * 1024
_DOCKER_COMMAND_TIMEOUT = 5.0
_COVERAGE_CONFIG = "[run]\nrelative_files = True\ntimid = True\n"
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

# Keep pytest's stdout out of the result protocol. Only the bounded artifacts leave scratch.
_CONTAINER_RUNNER = """
import base64
import json
import subprocess
import sys
from pathlib import Path

scratch = Path('/tmp')
reports = scratch / 'reports'
config = sys.argv[2]
if config:
    (scratch / 'coverage.ini').write_text(config, encoding='utf-8')
code = subprocess.run(
    [sys.executable, '-I', '-B', '-c', sys.argv[1], str(reports), *sys.argv[5:]],
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
).returncode

def artifact(path, limit):
    if not path.is_file():
        return None
    with path.open('rb') as stream:
        data = stream.read(int(limit) + 1)
    if len(data) > int(limit):
        raise ValueError('Test artifact exceeded its size limit')
    return base64.b64encode(data).decode('ascii')

print(json.dumps([
    code,
    artifact(reports, sys.argv[3]),
    artifact(scratch / 'coverage', sys.argv[4]) if config and code == 0 else None,
]))
"""

_T = TypeVar("_T")


async def _complete(operation: Coroutine[object, object, _T]) -> _T:
    """Allow bounded workspace or runtime operations to finish before propagating cancellation."""
    task = asyncio.create_task(operation)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        while not task.done():
            try:
                await asyncio.wait({task})
            except asyncio.CancelledError:
                continue
        if not task.cancelled():
            task.exception()
        raise


async def snapshot_workspace(repo: Path, target: Path, *, live: bool = False) -> str:
    return await _complete(asyncio.to_thread(snapshot, repo, target, live=live))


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


def snapshot(repo: Path, target: Path, *, live: bool = False) -> str:
    """Copy regular files and compute the SHA-256 of their sorted path/digest manifest."""
    credentials = {
        ".aws",
        ".azure",
        ".config",
        ".docker",
        ".git-credentials",
        ".gnupg",
        ".kube",
        ".netrc",
        ".npmrc",
        ".pypirc",
        ".ssh",
        "credentials.json",
        "service-account.json",
        "id_rsa",
        "id_ed25519",
    }
    sensitive_suffixes = {".key", ".pem", ".p12", ".pfx"}
    manifest: dict[str, str] = {}
    total_size = entries = 0

    open_directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW

    def copy_tree(source: int, relative: Path, destination: Path) -> None:
        nonlocal total_size, entries
        destination.mkdir()
        for name in os.listdir(source):
            entry = relative / name
            if (
                name in _IGNORED
                or name.startswith((".env", ".coverage"))
                or entry.suffix in {".pyc", ".pyo"}
                or (live and (name in credentials or entry.suffix.lower() in sensitive_suffixes))
            ):
                continue
            entries += 1
            if entries > _MAX_SNAPSHOT_ENTRIES:
                raise ValueError("Repository snapshot has too many entries")
            mode = os.stat(name, dir_fd=source, follow_symlinks=False).st_mode
            output = destination / name
            if stat.S_ISDIR(mode):
                child = os.open(name, open_directory, dir_fd=source)
                try:
                    copy_tree(child, entry, output)
                finally:
                    os.close(child)
                continue
            if not stat.S_ISREG(mode):
                raise ValueError(f"Unsupported workspace entry: {entry}")
            with os.fdopen(
                os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=source), "rb"
            ) as file:
                remaining = _MAX_SNAPSHOT_BYTES - total_size
                if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                    raise ValueError(f"Unsupported workspace entry: {entry}")
                data = file.read(remaining + 1)
            total_size += len(data)
            if total_size > _MAX_SNAPSHOT_BYTES:
                raise ValueError("Repository snapshot exceeds the size limit")
            output.write_bytes(data)
            manifest[entry.as_posix()] = hashlib.sha256(data).hexdigest()

    source = os.open(repo, open_directory)
    try:
        copy_tree(source, Path(), target)
    finally:
        os.close(source)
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


def _test_result(outcomes: bytes | None, exit_code: int, selected: list[str]) -> TestRun:
    def error(message: str) -> TestRun:
        return TestRun(set(), set(), message)

    if exit_code == 5:
        return error("Pytest found no tests")
    if exit_code not in (0, 1):
        return error(f"Pytest infrastructure failed (exit {exit_code})")
    if outcomes is None:
        return error("Pytest produced no test reports")
    try:
        collection_errors, reports = json.loads(outcomes)
        if type(collection_errors) is not int or collection_errors < 0:
            raise ValueError
        if not isinstance(reports, list) or any(
            not isinstance(report, list)
            or len(report) != 4
            or not isinstance(report[0], str)
            or report[1] not in ("setup", "call", "teardown")
            or report[2] not in ("passed", "failed", "skipped")
            or type(report[3]) is not bool
            for report in reports
        ):
            raise ValueError
    except (TypeError, ValueError, RecursionError):
        return error("Pytest produced malformed test reports")
    if collection_errors or any(
        phase != "call" and outcome == "failed" for _, phase, outcome, _ in reports
    ):
        return error("Pytest collection, setup or teardown failed")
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
    if passed & failed or bool(failed) != (exit_code == 1):
        return error("Pytest exit code did not match its test reports")
    if selected and (passed | failed) != set(selected):
        return error("Selected tests did not produce the expected test reports")
    if not passed and not failed:
        return error("Pytest ran no passing or failing tests")
    return TestRun(passed, failed)


@dataclass(frozen=True)
class _Docker:
    command: tuple[str, ...]
    image: str


async def _docker_command(
    command: tuple[str, ...],
    *args: str,
    timeout: float = _DOCKER_COMMAND_TIMEOUT,
    output_limit: int = 1024 * 1024,
) -> tuple[int, bytes]:
    launch = asyncio.create_task(
        asyncio.create_subprocess_exec(
            *command,
            *args,
            env={"PATH": os.defpath, "LANG": "C.UTF-8"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    )

    async def reap() -> None:
        process = await launch
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        while await process.stdout.read(65536):
            pass
        await process.wait()

    try:
        process = await asyncio.shield(launch)
        async with asyncio.timeout(timeout):
            try:
                await process.stdout.readexactly(output_limit + 1)
            except asyncio.IncompleteReadError as exc:
                return await process.wait(), exc.partial
            raise RuntimeError(f"Docker {args[0]} output exceeded its size limit")
    except TimeoutError as exc:
        raise RuntimeError(f"Docker {args[0]} exceeded its wall time limit") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not launch the Docker CLI: {exc.strerror}") from exc
    finally:
        if not launch.done() or (not launch.cancelled() and launch.exception() is None):
            await _complete(reap())


async def _docker_json(command: tuple[str, ...], *args: str, failure: str) -> dict:
    code, output = await _docker_command(command, *args)
    if code:
        raise RuntimeError(f"{failure} (Docker exit {code})")
    try:
        result = json.loads(output)
        if not isinstance(result, dict):
            raise TypeError
    except (TypeError, ValueError, RecursionError) as exc:
        raise RuntimeError(f"{failure}: Docker returned invalid metadata") from exc
    return result


async def _rootless_docker(settings: Settings, config: Path) -> _Docker:
    if settings.sandbox_backend != "rootless-docker":
        raise RuntimeError("Live execution requires ANDON_SANDBOX_BACKEND=rootless-docker")
    if not settings.sandbox_image:
        raise RuntimeError("Set ANDON_SANDBOX_IMAGE to a trusted, locally available image")
    socket = settings.sandbox_docker_socket
    if socket is None or not socket.is_absolute():
        raise RuntimeError("Set ANDON_SANDBOX_DOCKER_SOCKET to an absolute local Unix socket path")
    if not hasattr(os, "geteuid") or os.geteuid() == 0:
        raise RuntimeError("Rootless Docker checks require an unprivileged host user")
    try:
        socket_stat = socket.lstat()
    except OSError as exc:
        raise RuntimeError(f"Cannot access the configured Docker socket: {exc.strerror}") from exc
    if not stat.S_ISSOCK(socket_stat.st_mode) or socket_stat.st_uid != os.geteuid():
        raise RuntimeError("The configured Docker socket must be a Unix socket owned by this user")
    executable = shutil.which("docker", path=os.defpath)
    if not executable:
        raise RuntimeError("Docker CLI is unavailable on the system executable path")

    config.mkdir()
    command = (executable, "--config", str(config), "--host", f"unix://{socket}")
    info = await _docker_json(
        command, "info", "--format", "{{json .}}", failure="Cannot query the local Docker daemon"
    )
    security = info.get("SecurityOptions")
    if not isinstance(security, list) or not any(
        isinstance(option, str) and option.split(",", 1)[0] == "name=rootless"
        for option in security
    ):
        raise RuntimeError("The configured local Docker daemon did not report rootless mode")
    if info.get("OSType") != "linux" or str(info.get("CgroupVersion")) != "2":
        raise RuntimeError("Rootless Docker must use Linux with cgroup v2")
    for label, keys in (
        ("CPU quotas", ("CpuCfsPeriod", "CpuCfsQuota")),
        ("memory and swap limits", ("MemoryLimit", "SwapLimit")),
        ("PID limits", ("PidsLimit",)),
    ):
        if not all(info.get(key) is True for key in keys):
            raise RuntimeError(f"The rootless Docker daemon cannot enforce {label}")

    image = await _docker_json(
        command,
        "image",
        "inspect",
        "--format",
        "{{json .}}",
        "--",
        settings.sandbox_image,
        failure="The configured sandbox image is unavailable locally",
    )
    image_id = image.get("Id")
    image_config = image.get("Config")
    if (
        not isinstance(image_id, str)
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id)
        or image.get("Os") != "linux"
        or not isinstance(image_config, dict)
    ):
        raise RuntimeError("The local sandbox image must have a valid Linux image ID and config")
    if image_config.get("Volumes"):
        raise RuntimeError("The local sandbox image declares volumes outside private scratch")
    return _Docker(command, image_id)


def _snapshot_mount(source: Path) -> str:
    spec = io.StringIO()
    csv.writer(spec, lineterminator="").writerow(
        ["type=bind", f"source={source}", "target=/work/source", "readonly"]
    )
    return spec.getvalue()


async def _remove_container(docker: _Docker, name: str) -> None:
    for _ in range(2):
        try:
            code, _ = await _docker_command(docker.command, "rm", "--force", "--volumes", name)
            if code == 0:
                return
            # A failed create may have left no container to remove.
            code, output = await _docker_command(
                docker.command, "ps", "--all", "--filter", f"name=^/{name}$", "--quiet"
            )
            if code == 0 and not output.strip():
                return
        except RuntimeError:
            pass
    raise RuntimeError(f"Could not confirm cleanup of rootless Docker container {name}")


async def _run_container(
    docker: _Docker,
    source: Path,
    python_args: list[str],
    timeout: float,
    *,
    output_limit: int,
) -> tuple[int, bytes]:
    name = f"andon-sandbox-{uuid4().hex}"
    args = [
        "create",
        f"--name={name}",
        "--pull=never",
        "--network=none",
        "--ipc=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=65532:65532",
        "--read-only",
        "--cpus=1",
        "--memory=512m",
        "--memory-swap=512m",
        "--pids-limit=64",
        "--ulimit=core=0:0",
        "--ulimit=fsize=16777216:16777216",
        "--log-driver=none",
        "--no-healthcheck",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
        "--workdir=/work/source",
        "--entrypoint=/usr/bin/env",
        "--mount",
        _snapshot_mount(source),
    ]
    args.extend(
        [
            docker.image,
            "-i",
            "PATH=/usr/local/bin:/usr/bin:/bin",
            "HOME=/tmp",
            "TMPDIR=/tmp",
            "LANG=C.UTF-8",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
            "COVERAGE_FILE=/tmp/coverage",
            "python",
            "-I",
            "-B",
            *python_args,
        ]
    )
    try:
        # Let an in-flight create resolve before removing its preassigned name.
        code, _ = await _complete(_docker_command(docker.command, *args))
        if code:
            raise RuntimeError(f"Could not create the restricted Docker container (exit {code})")
        attach_code, output = await _docker_command(
            docker.command, "start", "--attach", name, timeout=timeout, output_limit=output_limit
        )
        state = await _docker_json(
            docker.command,
            "container",
            "inspect",
            "--format",
            "{{json .State}}",
            name,
            failure="Could not inspect the Docker container's exit state",
        )
        if state.get("OOMKilled") is True:
            raise RuntimeError("The Docker container exceeded its memory limit")
        exit_code = state.get("ExitCode")
        if (
            state.get("Status") != "exited"
            or state.get("OOMKilled") is not False
            or state.get("Error") != ""
            or type(exit_code) is not int
            or not 0 <= exit_code <= 255
            or attach_code not in (0, exit_code)
        ):
            raise RuntimeError(f"The Docker container did not exit cleanly (attach {attach_code})")
        return exit_code, output
    finally:
        await _complete(_remove_container(docker, name))


async def sandbox_ready(settings: Settings) -> str:
    """Check the configured live backend and return a pinned Docker image if used."""
    if settings.sandbox_backend == "reviewed-demo":
        if not shutil.which("prlimit", path=os.defpath):
            raise RuntimeError("The reviewed demo runner requires prlimit")
        return ""
    try:
        with TemporaryDirectory(prefix="andon-docker-check-") as directory:
            workspace = Path(directory).resolve()
            docker = await _rootless_docker(settings, workspace / "docker")
            source = workspace / "source"
            source.mkdir()
            (source / "probe").write_text("ready", encoding="utf-8")
            code, output = await _run_container(
                docker,
                source,
                [
                    "-c",
                    (
                        "import pytest, pytest_cov.plugin\n"
                        "from pathlib import Path\n"
                        "print(Path('probe').read_text(encoding='utf-8'))\n"
                    ),
                ],
                settings.baseline_timeout_s,
                output_limit=4096,
            )
            if code != 0 or output.strip() != b"ready":
                raise RuntimeError(
                    f"Sandbox readiness probe could not import pytest/pytest-cov or read its "
                    f"snapshot (exit {code})"
                )
            return docker.image
    except OSError as exc:
        raise RuntimeError(f"Could not prepare the Docker readiness check: {exc.strerror}") from exc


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


def _pytest_options(work: Path, tests: list[str] | None, coverage: bool) -> list[str]:
    options = ["-q", "-p", "no:cacheprovider", "-o", "addopts=", "--basetemp", str(work / "tmp")]
    if coverage:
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
    return [*options, "--", *(tests or [])]


def _decode_artifact(value: object, limit: int) -> bytes | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError
    data = base64.b64decode(value, validate=True)
    if len(data) > limit:
        raise ValueError
    return data


async def _run_rootless_pytest(
    workspace: Path,
    settings: Settings,
    timeout: float,
    tests: list[str] | None,
    coverage: bool,
    timings: dict[str, float] | None,
) -> TestRun:
    preparing = perf_counter()
    docker = await _rootless_docker(settings, workspace / "docker")
    launched = perf_counter()
    if timings is not None:
        timings["test_process_startup"] = (launched - preparing) * 1000
    try:
        exit_code, output = await _run_container(
            docker,
            workspace / "source",
            [
                "-c",
                _CONTAINER_RUNNER,
                _RUNNER,
                _COVERAGE_CONFIG if coverage else "",
                str(_MAX_REPORT_BYTES),
                str(_MAX_COVERAGE_BYTES),
                *_pytest_options(Path("/tmp"), tests, coverage),
            ],
            timeout,
            output_limit=4096 + 4 * ((_MAX_REPORT_BYTES + (coverage * _MAX_COVERAGE_BYTES)) // 3),
        )
    finally:
        if timings is not None:
            timings["pytest_execution"] = (perf_counter() - launched) * 1000
    if exit_code != 0:
        return TestRun(set(), set(), f"Docker pytest runner failed (exit {exit_code})")
    try:
        pytest_code, report, measurement = json.loads(output)
        if type(pytest_code) is not int:
            raise ValueError
        outcomes = _decode_artifact(report, _MAX_REPORT_BYTES)
        data = _decode_artifact(measurement, _MAX_COVERAGE_BYTES if coverage else 0)
    except (TypeError, ValueError, RecursionError):
        return TestRun(set(), set(), "Docker pytest runner produced malformed results")
    result = _test_result(outcomes, pytest_code, tests or [])
    if coverage and not result.message and not result.failed:
        if not data:
            return TestRun(set(), set(), "Docker baseline produced no coverage data")
        (workspace / "coverage").write_bytes(data)
    return result


async def run_pytest(
    workspace: Path,
    digest: str,
    timeout: float,
    *,
    tests: list[str] | None = None,
    coverage: bool = False,
    timings: dict[str, float] | None = None,
    settings: Settings | None = None,
) -> TestRun:
    """Run a bounded subprocess with no inherited credentials or pytest plugins."""
    local_live = settings is not None and settings.inference_mode == "live"
    if local_live:
        if settings.sandbox_backend != "reviewed-demo":
            return await _run_rootless_pytest(
                workspace, settings, timeout, tests, coverage, timings
            )
        if digest not in _REVIEWED_DEMO_SHA256:
            return TestRun(
                set(), set(), "Live local execution requires a built-in reviewed checkout snapshot"
            )

    limiter = shutil.which("prlimit", path=os.defpath)
    isolated = None if local_live else _isolation(workspace)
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
    if coverage:
        # Use the Python tracer so repeated calls retain each test's dynamic context.
        (workspace / "coverage.ini").write_text(_COVERAGE_CONFIG, encoding="utf-8")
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
        *_pytest_options(work, tests, coverage),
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
    report = workspace / "reports"
    outcomes = None
    if report.is_file():
        with report.open("rb") as file:
            outcomes = file.read(_MAX_REPORT_BYTES + 1)
        if len(outcomes) > _MAX_REPORT_BYTES:
            return TestRun(set(), set(), "Pytest test reports exceeded the size limit")
    return _test_result(outcomes, process.returncode, tests or [])


async def evaluate_mutant(
    repo: Path,
    mutant: Mutant,
    patched: str,
    tests: list[str],
    settings: Settings,
    *,
    reviewed: bool = False,
    expected_digest: str | None = None,
    timings: dict[str, float] | None = None,
) -> Mutant:
    started = perf_counter()
    status = MutantStatus.ERROR
    killed_by: list[str] = []
    live = settings.inference_mode == "live"
    local_live = live and settings.sandbox_backend == "reviewed-demo"
    if tests and reviewed != live:
        try:
            with TemporaryDirectory(prefix="andon-mutant-") as directory:
                workspace = Path(directory).resolve()
                source = workspace / "source"
                copying = perf_counter()
                digest = await snapshot_workspace(
                    Path(repo).resolve(), source, live=live and not local_live
                )
                if timings is not None:
                    timings["sandbox_initialization"] = (perf_counter() - copying) * 1000
                if expected_digest is not None and digest != expected_digest:
                    raise RuntimeError("The checkout changed after baseline coverage")
                if local_live:
                    if expected_digest is None or digest not in _REVIEWED_DEMO_SHA256:
                        raise RuntimeError(
                            "Live local mutation requires a matching reviewed baseline"
                        )
                    if mutant.file not in _DEMO_FILES:
                        raise ValueError(
                            "Only reviewed checkout implementation files can be mutated"
                        )
                    hunk = Hunk(
                        file=mutant.file,
                        start=mutant.line_start,
                        end=mutant.line_end,
                        text=mutant.original,
                    )
                    if admit_prior(mutant, hunk) is None:
                        raise ValueError("Mutation does not reproduce from approved instructions")
                    original, _ = decode_source(
                        mutant.file, source_file(source, mutant.file).read_bytes()
                    )
                    validate_ast_edit(original, patched)
                if live or (trusted_demo(digest) and _catalog_match(source, mutant)):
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
                            settings=settings,
                        )
                        if not result.message:
                            status = MutantStatus.KILLED if result.failed else MutantStatus.SURVIVED
                            killed_by = [node for node in selected if node in result.failed]
        except (OSError, RuntimeError, ValueError, SyntaxError, subprocess.SubprocessError):
            if live and expected_digest is not None:
                raise
    return mutant.model_copy(
        update={
            "status": status,
            "killed_by": killed_by,
            "latency_ms": (perf_counter() - started) * 1000,
        }
    )
