"""Run the stopped and reworked checkout demonstration in disposable Git repositories."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo" / "checkout"
TASK = "Add partial refunds capped at the remaining refundable amount."


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def prepare(repo: Path) -> None:
    shutil.copytree(
        DEMO,
        repo,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".coverage*"),
    )
    refunds = repo / "checkout" / "refunds.py"
    current = refunds.read_bytes()
    refunds.write_bytes((repo / "scenarios" / "refunds_base.py").read_bytes())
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


def demo_run(repo: Path, output: Path, expected: str, code: int, compare: bool = False):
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
    if compare:
        command.append("--no-ultra")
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".andon")
    parser.add_argument("--record", type=Path, help="Copy generated JSONL files to this directory")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="andon-demo-") as work:
        repo = Path(work) / "checkout"
        prepare(repo)
        stopped = demo_run(repo, args.output, "cord", 1)
        print("Applying the demonstration test-only rework.")
        source = repo / "scenarios" / "refund_rework.py"
        shutil.copyfile(source, repo / "tests" / "test_refund_rework.py")
        shipped = demo_run(repo, args.output, "pass", 0)
    if args.record:
        args.record.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stopped, args.record / "mock-stopped.jsonl")
        shutil.copyfile(shipped, args.record / "mock-shipped.jsonl")


if __name__ == "__main__":
    main()
