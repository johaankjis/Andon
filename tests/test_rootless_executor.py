import asyncio
import base64
import csv
import json
import stat
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from coverage import CoverageData

from andon import sandbox
from andon.config import Settings
from andon.coverage_map import collect_coverage
from andon.models import Hunk, Mutant, MutantStatus, Style

IMAGE_ID = "sha256:" + "a" * 64
PASSED = "test_billing.py::test_total[one::cent]"
FAILED = "test_billing.py::test_limit"


class Runtime:
    def __init__(self):
        self.calls = []
        self.containers = set()
        self.info = {
            "SecurityOptions": ["name=seccomp,profile=builtin", "name=rootless"],
            "OSType": "linux",
            "CgroupVersion": "2",
            "CpuCfsPeriod": True,
            "CpuCfsQuota": True,
            "MemoryLimit": True,
            "SwapLimit": True,
            "PidsLimit": True,
        }
        self.image = {"Id": IMAGE_ID, "Os": "linux", "Config": {"Volumes": None}}
        self.info_exit = 0
        self.image_exit = 0
        self.container_exit = 0
        self.attach_exit = 0
        self.oom = False
        self.rm_failures = 0
        self.output = b"ready\n"
        self.source_files = {}

    async def command(self, command, *args, **kwargs):
        self.calls.append((command, args, kwargs))
        match args:
            case ("info", *_):
                return self.info_exit, json.dumps(self.info).encode()
            case ("image", "inspect", *_):
                return self.image_exit, json.dumps(self.image).encode()
            case ("create", name, *_):
                self.containers.add(name.removeprefix("--name="))
                mount = next(csv.reader([args[args.index("--mount") + 1]]))
                source = Path(mount[1].removeprefix("source="))
                self.source_files = {
                    file.relative_to(source).as_posix(): file.read_bytes()
                    for file in source.rglob("*")
                    if file.is_file()
                }
                return 0, b"container-id\n"
            case ("start", "--attach", name):
                assert name in self.containers
                return self.attach_exit, self.output
            case ("container", "inspect", *_, name):
                assert name in self.containers
                return 0, json.dumps(
                    {
                        "Status": "exited",
                        "OOMKilled": self.oom,
                        "Error": "",
                        "ExitCode": self.container_exit,
                    }
                ).encode()
            case ("rm", "--force", "--volumes", name):
                if self.rm_failures:
                    self.rm_failures -= 1
                    return 1, b""
                self.containers.remove(name)
                return 0, b""
            case ("ps", *_):
                return 0, b"container-id\n" if self.containers else b""
        raise AssertionError(args)


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    runtime = Runtime()
    endpoint = tmp_path / "docker.sock"
    original_lstat = Path.lstat

    def lstat(path, *args, **kwargs):
        if path == endpoint:
            return SimpleNamespace(st_uid=1000, st_mode=stat.S_IFSOCK)
        return original_lstat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", lstat)
    monkeypatch.setattr(sandbox.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(
        sandbox.shutil, "which", lambda name, **_: name if name == "docker" else None
    )
    monkeypatch.setattr(sandbox, "_docker_command", runtime.command)
    settings = Settings(
        _env_file=None,
        inference_mode="live",
        sandbox_backend="rootless-docker",
        sandbox_docker_socket=endpoint,
        sandbox_image="andon-sandbox:local",
        data_dir=tmp_path / "data",
    )
    return runtime, settings


async def test_readiness_checks_daemon_image_and_runtime_restrictions(runtime):
    docker, settings = runtime
    await sandbox.sandbox_ready(settings)
    assert not docker.containers
    assert [args[0] for _, args, _ in docker.calls] == [
        "info",
        "image",
        "create",
        "start",
        "container",
        "rm",
    ]
    command, args, _ = docker.calls[2]
    assert command[-2:] == ("--host", f"unix://{settings.sandbox_docker_socket}")
    assert command[1] == "--config"
    assert not Path(command[2]).exists()
    assert {
        "--pull=never",
        "--network=none",
        "--ipc=none",
        "--cap-drop=ALL",
        "--read-only",
        "--security-opt=no-new-privileges",
        "--user=65532:65532",
        "--cpus=1",
        "--memory=512m",
        "--memory-swap=512m",
        "--pids-limit=64",
        "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
        "--log-driver=none",
        "--no-healthcheck",
    } <= set(args)
    assert args[args.index(IMAGE_ID) + 1] == "-i"
    assert args.count("--mount") == 1
    mount = next(csv.reader([args[args.index("--mount") + 1]]))
    assert mount[1].endswith("/source")
    assert mount[2:] == ["target=/work/source", "readonly"]
    assert ".sock" not in " ".join(args)
    assert docker.calls[3][2]["timeout"] == settings.baseline_timeout_s


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("sandbox_backend", "disabled", "ANDON_SANDBOX_BACKEND"),
        ("sandbox_image", "", "ANDON_SANDBOX_IMAGE"),
        ("sandbox_docker_socket", Path("docker.sock"), "absolute local Unix socket"),
        ("sandbox_docker_socket", Path("/nonexistent/andon/docker.sock"), "Cannot access"),
    ],
)
async def test_readiness_fails_closed_before_using_docker(runtime, field, value, message):
    docker, settings = runtime
    with pytest.raises(RuntimeError, match=message):
        await sandbox.sandbox_ready(settings.model_copy(update={field: value}))
    assert not docker.calls


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("SecurityOptions", ["name=userns"], "rootless mode"),
        ("CgroupVersion", "1", "cgroup v2"),
        ("CpuCfsQuota", False, "CPU quotas"),
        ("MemoryLimit", False, "memory and swap limits"),
        ("SwapLimit", False, "memory and swap limits"),
        ("PidsLimit", False, "PID limits"),
    ],
)
async def test_readiness_requires_rootless_daemon_with_resource_limits(
    runtime, field, value, message
):
    docker, settings = runtime
    docker.info[field] = value
    with pytest.raises(RuntimeError, match=message):
        await sandbox.sandbox_ready(settings)
    assert [args[0] for _, args, _ in docker.calls] == ["info"]


async def test_readiness_rejects_root_host_and_non_socket(runtime, monkeypatch):
    docker, settings = runtime
    monkeypatch.setattr(sandbox.os, "geteuid", lambda: 0)
    with pytest.raises(RuntimeError, match="unprivileged host user"):
        await sandbox.sandbox_ready(settings)
    monkeypatch.setattr(sandbox.os, "geteuid", lambda: 1001)
    with pytest.raises(RuntimeError, match="Unix socket owned by this user"):
        await sandbox.sandbox_ready(settings)
    assert not docker.calls


async def test_readiness_rejects_unavailable_daemon_and_image(runtime):
    docker, settings = runtime
    docker.info_exit = 1
    with pytest.raises(RuntimeError, match="Cannot query the local Docker daemon"):
        await sandbox.sandbox_ready(settings)
    docker.info_exit = 0
    docker.image_exit = 1
    with pytest.raises(RuntimeError, match="image is unavailable locally"):
        await sandbox.sandbox_ready(settings)
    docker.image_exit = 0
    docker.image["Config"]["Volumes"] = {"/scratch": {}}
    with pytest.raises(RuntimeError, match="declares volumes"):
        await sandbox.sandbox_ready(settings)
    assert all(args[0] in {"info", "image"} for _, args, _ in docker.calls)


@pytest.fixture
def billing(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    original = "    return subtotal + 1\n"
    (repo / "billing.py").write_text(f"def total(subtotal):\n{original}")
    (repo / "test_billing.py").write_text("# Runtime fixture\n")
    (repo / ".env").write_text("TEST_SENTINEL=example\n")
    hunk = Hunk(file="billing.py", start=2, end=2, text=original)
    mutant = Mutant(
        id="subtotal",
        generation=1,
        style=Style.ARITHMETIC,
        file=hunk.file,
        line_start=2,
        line_end=2,
        original=original,
        replacement="    return subtotal + 2\n",
        rationale="Adds an extra cent to the total",
    )
    return repo, hunk, mutant


def artifacts(code, reports, coverage=None):
    encoded_reports = base64.b64encode(json.dumps([0, reports]).encode()).decode()
    encoded_coverage = base64.b64encode(coverage).decode() if coverage is not None else None
    return json.dumps([code, encoded_reports, encoded_coverage]).encode()


async def test_live_mutants_run_exact_nodes_on_the_disposable_snapshot(runtime, billing):
    docker, settings = runtime
    repo, hunk, mutant = billing
    patched = sandbox.validate_mutant(repo, [hunk], mutant)
    for output, expected, killed_by in (
        (artifacts(0, [[PASSED, "call", "passed", False]]), MutantStatus.ERROR, []),
        (artifacts(1, [[FAILED, "call", "failed", False]]), MutantStatus.ERROR, []),
        (
            artifacts(1, [[PASSED, "call", "passed", False], [FAILED, "call", "failed", False]]),
            MutantStatus.KILLED,
            [FAILED],
        ),
        (
            artifacts(0, [[PASSED, "call", "passed", False], [FAILED, "call", "passed", False]]),
            MutantStatus.SURVIVED,
            [],
        ),
        (b"{malformed", MutantStatus.ERROR, []),
    ):
        docker.output = output
        result = await sandbox.evaluate_mutant(repo, mutant, patched, [PASSED, FAILED], settings)
        assert (result.status, result.killed_by) == (expected, killed_by)
        assert not docker.containers
    create = next(args for _, args, _ in docker.calls if args[0] == "create")
    assert create[-3:] == ("--", PASSED, FAILED)
    assert docker.source_files == {
        "billing.py": patched.encode(),
        "test_billing.py": b"# Runtime fixture\n",
    }
    assert (repo / "billing.py").read_text().endswith(mutant.original)


async def test_live_never_uses_reviewed_fallback(runtime, billing, tmp_path, monkeypatch):
    docker, settings = runtime
    repo, hunk, mutant = billing
    digest = sandbox.snapshot(repo, tmp_path / "reviewed")
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    patched = sandbox.validate_mutant(repo, [hunk], mutant)
    for patch, reviewed, config in (
        (patched, True, settings),
        (patched + "# stale patch", False, settings),
        (patched, False, settings.model_copy(update={"sandbox_backend": "disabled"})),
    ):
        result = await sandbox.evaluate_mutant(
            repo, mutant, patch, [PASSED], config, reviewed=reviewed
        )
        assert result.status == MutantStatus.ERROR
    baseline = await collect_coverage(
        repo, [hunk], settings.model_copy(update={"sandbox_backend": "disabled"})
    )
    assert not baseline.ok
    assert "ANDON_SANDBOX_BACKEND" in baseline.message
    assert not docker.calls


async def test_live_baseline_measures_current_isolated_test_contexts(runtime, billing, tmp_path):
    docker, settings = runtime
    repo, hunk, _ = billing
    file = tmp_path / "coverage"
    coverage = CoverageData(basename=str(file))
    coverage.set_context(f"{PASSED}|run")
    coverage.add_lines({"/work/source/billing.py": {2}})
    coverage.write()
    docker.output = artifacts(0, [[PASSED, "call", "passed", False]], file.read_bytes())
    green = await collect_coverage(repo, [hunk], settings)
    assert green.ok
    assert green.reviewed_catalog is None
    assert green.tests_by_line == {("billing.py", 2): [PASSED]}
    create = next(args for _, args, _ in docker.calls if args[0] == "create")
    assert "--cov-context=test" in create
    assert create[-1] == "--"
    docker.output = artifacts(1, [[FAILED, "call", "failed", False]])
    red = await collect_coverage(repo, [hunk], settings)
    assert not red.ok
    assert red.message == f"Baseline tests failed: {FAILED}"
    assert len([args for _, args, _ in docker.calls if args[0] == "create"]) == 2


async def test_runtime_failure_and_cleanup_retry(runtime):
    docker, settings = runtime
    docker.oom = True
    docker.container_exit = 137
    docker.attach_exit = 137
    docker.rm_failures = 1
    with pytest.raises(RuntimeError, match="memory limit"):
        await sandbox.sandbox_ready(settings)
    assert [args[0] for _, args, _ in docker.calls][-3:] == ["rm", "ps", "rm"]
    assert not docker.containers


async def test_timed_out_container_is_removed(runtime, monkeypatch):
    docker, settings = runtime

    async def timed_out(command, *args, **kwargs):
        if args[0] == "start":
            raise RuntimeError("Docker start exceeded its wall time limit")
        return await docker.command(command, *args, **kwargs)

    monkeypatch.setattr(sandbox, "_docker_command", timed_out)
    with pytest.raises(RuntimeError, match="wall time limit"):
        await sandbox.sandbox_ready(settings)
    assert [args[0] for _, args, _ in docker.calls][-1] == "rm"
    assert not docker.containers


@pytest.mark.parametrize("phase", ["create", "start"])
async def test_cancellation_cleans_up_even_during_container_creation(runtime, monkeypatch, phase):
    docker, settings = runtime
    entered = asyncio.Event()
    resume = asyncio.Event()

    async def delayed(command, *args, **kwargs):
        if args[0] == phase:
            entered.set()
            await resume.wait()
        return await docker.command(command, *args, **kwargs)

    monkeypatch.setattr(sandbox, "_docker_command", delayed)
    task = asyncio.create_task(sandbox.sandbox_ready(settings))
    await asyncio.wait_for(entered.wait(), 2)
    task.cancel()
    await asyncio.sleep(0)
    resume.set()
    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, 2)
    assert [args[0] for _, args, _ in docker.calls][-1] == "rm"
    assert not docker.containers


async def test_command_limits_output_and_wall_time_and_scrubs_environment(monkeypatch):
    monkeypatch.setenv("FIREWORKS_API_KEY", "example-test-sentinel")
    code, output = await sandbox._docker_command(
        (sys.executable,), "-c", "import os; print('FIREWORKS_API_KEY' in os.environ)"
    )
    assert (code, output) == (0, b"False\n")
    with pytest.raises(RuntimeError, match="output exceeded"):
        await sandbox._docker_command((sys.executable,), "-c", "print('x' * 1000)", output_limit=10)
    with pytest.raises(RuntimeError, match="wall time limit"):
        await sandbox._docker_command(
            (sys.executable,), "-c", "import time; time.sleep(10)", timeout=0.1
        )
