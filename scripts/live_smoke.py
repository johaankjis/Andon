"""Explicit opt-in, one-candidate Fireworks smoke run against a disposable checkout."""

import argparse
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from mock_demo import ROOT, git

from andon.config import Settings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--allow-live", action="store_true", help="Authorize one live mutation attempt"
    )
    args = parser.parse_args()
    if not args.allow_live:
        parser.error("Use --allow-live to authorize a Fireworks smoke attempt")
    settings = Settings()
    if settings.inference_mode != "live":
        parser.error("Set ANDON_INFERENCE_MODE=live first")
    if settings.generations != 1 or settings.population != 1:
        parser.error("Set ANDON_GENERATIONS=1 and ANDON_POPULATION=1 for this smoke run")

    with TemporaryDirectory(prefix="andon-live-smoke-") as directory:
        repo = Path(directory)
        source = repo / "charges.py"
        source.write_text("def charge(cents):\n    return cents + 2\n", encoding="utf-8")
        (repo / "test_charges.py").write_text(
            "from charges import charge\n\ndef test_charge():\n    assert charge(100) == 103\n",
            encoding="utf-8",
        )
        git(repo, "init", "--quiet")
        git(repo, "add", ".")
        git(
            repo,
            "-c",
            "user.name=Andon Smoke",
            "-c",
            "user.email=demo@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "Order charge baseline",
        )
        source.write_text("def charge(cents):\n    return cents + 3\n", encoding="utf-8")
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "andon",
                "run",
                "--repo",
                str(repo),
                "--base",
                "HEAD",
                "--task",
                "Validate the updated integer-cent order charge and rounding boundaries.",
            ],
            cwd=ROOT,
            check=False,
        )
        return result.returncode


if __name__ == "__main__":
    sys.exit(main())
