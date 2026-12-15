"""Run the stopped and reworked checkout demonstration in disposable Git repositories."""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from andon.diff import source_file

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo" / "checkout"
TASK = "Add partial refunds capped at the remaining refundable amount."


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", f"core.hooksPath={os.devnull}", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def prepare(repo: Path) -> None:
    shutil.copytree(
        DEMO,
        repo,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".coverage*"),
    )
    refunds = source_file(repo, "checkout/refunds.py")
    current = refunds.read_bytes()
    refund_tests = source_file(repo, "tests/test_refunds.py")
    current_tests = refund_tests.read_bytes()
    refunds.write_bytes(source_file(repo, "scenarios/refunds_base.py").read_bytes())
    refund_tests.write_bytes(source_file(repo, "scenarios/refund_tests_base.py").read_bytes())
    git(repo, "init", "--quiet", "--initial-branch=demo")
    git(repo, "add", ".")
    git(
        repo,
        "-c",
        "user.name=Andon Demo",
        "-c",
        "user.email=demo@example.invalid",
        "commit",
        "--quiet",
        "-m",
        "Checkout before the partial refunds change",
    )
    refunds.write_bytes(current)
    refund_tests.write_bytes(current_tests)


def demo_run(
    repo: Path,
    output: Path,
    expected: str,
    code: int,
    recheck: Path | None = None,
    *,
    no_ultra: bool = False,
):
    environment = {
        **os.environ,
        "ANDON_INFERENCE_MODE": "mock",
        "ANDON_DATA_DIR": str(output.resolve()),
        "ANDON_SEED": "0",
    }
    command = [
        sys.executable,
        "-m",
        "andon",
        "run",
        "--repo",
        str(repo),
        "--base",
        "HEAD",
        "--task",
        TASK,
    ]
    if no_ultra:
        command.append("--no-ultra")
    if recheck:
        environment["ANDON_RECHECK_RECEIPT"] = str(recheck.resolve())
    else:
        environment.pop("ANDON_RECHECK_RECEIPT", None)
    completed = subprocess.run(
        command, cwd=ROOT, env=environment, capture_output=True, text=True, check=False
    )
    if completed.returncode != code:
        raise RuntimeError(
            f"{expected} expected exit {code}, got {completed.returncode}: "
            f"{completed.stdout}{completed.stderr}"
        )
    receipt = Path(completed.stdout.strip()).with_suffix(".json")
    body = json.loads(receipt.read_text())
    if body["verdict"] != expected or body["inference_mode"] != "mock":
        raise RuntimeError(f"Unexpected verdict or inference mode in {receipt}")
    print(completed.stderr, end="")
    print(receipt)
    return output / "events" / (body["run_id"] + ".jsonl")


def stop(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def serve_demo(output: Path, stack: ExitStack) -> tuple[subprocess.Popen, subprocess.Popen]:
    environment = {**os.environ, "ANDON_DATA_DIR": str(output.resolve())}
    backend = subprocess.Popen(
        [sys.executable, "-m", "andon", "serve"],
        cwd=ROOT,
        env=environment,
        start_new_session=True,
    )
    stack.callback(stop, backend)
    frontend = subprocess.Popen(
        ["npm", "run", "dev", "--", "--strictPort", "--host", "127.0.0.1"],
        cwd=ROOT / "dashboard",
        start_new_session=True,
    )
    stack.callback(stop, frontend)
    return backend, frontend


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path(os.getenv("ANDON_DATA_DIR", ROOT / ".andon"))
    )
    parser.add_argument("--record", type=Path, help="Copy generated JSONL files to this directory")
    parser.add_argument("--serve", action="store_true", help="Keep the local dashboard open")
    parser.add_argument("--compare", action="store_true", help="Add a mock --no-ultra run")
    args = parser.parse_args()
    with ExitStack() as stack:
        services = serve_demo(args.output, stack) if args.serve else ()
        with TemporaryDirectory(prefix="andon-demo-") as work:
            repo = Path(work) / "checkout"
            prepare(repo)
            stopped = demo_run(repo, args.output, "cord", 1)
            print("Applying the demonstration test-only rework.", flush=True)
            source = source_file(repo, "rework/rework_refund_boundaries.py")
            destination = repo / "tests" / "test_refund_rework.py"
            if destination.parent.is_symlink() or destination.is_symlink():
                raise ValueError("The demo rework destination must be a regular checkout path")
            shutil.copyfile(source, destination)
            first_receipt = args.output / "receipts" / stopped.with_suffix(".json").name
            shipped = demo_run(repo, args.output, "pass", 0, recheck=first_receipt)
            comparison = (
                demo_run(repo, args.output, "pass", 0, recheck=first_receipt, no_ultra=True)
                if args.compare
                else None
            )
        if args.record:
            args.record.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(stopped, args.record / "mock-stopped.jsonl")
            shutil.copyfile(shipped, args.record / "mock-shipped.jsonl")
            if comparison:
                shutil.copyfile(comparison, args.record / "mock-comparison.jsonl")
        try:
            while services:
                for service in services:
                    if service.poll() is not None:
                        raise RuntimeError(f"A local service exited with code {service.returncode}")
                sleep(0.5)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
