"""Read current-side Git hunks using paths relative to the inspection root."""

import asyncio
import io
import os
import re
import subprocess
import tokenize
from dataclasses import dataclass
from pathlib import Path

from andon.models import Hunk

_RANGE = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", re.MULTILINE)


def source_file(repo: Path, name: str) -> Path:
    relative = Path(name)
    if relative.is_absolute() or not relative.parts or ".." in relative.parts:
        raise ValueError(f"Invalid repository path: {name}")
    path = repo
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Symlink in source path: {name}")
    if not path.is_file():
        raise ValueError(f"Missing source file: {name}")
    return path


def decode_source(name: str, content: bytes) -> tuple[str, str]:
    if b"\0" in content:
        raise ValueError(f"Binary source file: {name}")
    encoding = "utf-8"
    if name.endswith(".py"):
        encoding, _ = tokenize.detect_encoding(io.BytesIO(content).readline)
    return content.decode(encoding), encoding


def source_lines(text: str) -> list[str]:
    return io.StringIO(text, newline="").readlines()


def _git(repo: Path, *args: str) -> bytes:
    result = subprocess.run(
        ["git", "--literal-pathspecs", "-c", "core.fsmonitor=false", "-C", str(repo), *args],
        capture_output=True,
        timeout=15,
        check=False,
    )
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip() or "Git command failed")
    return result.stdout


def _paths(output: bytes) -> list[str]:
    return [os.fsdecode(path) for path in output.split(b"\0") if path]


@dataclass
class DiffScope:
    hunks: list[Hunk]
    deleted: list[str]


def _read_scope(repo: Path, base: str) -> DiffScope:
    revision = _git(repo, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}")
    options = ["--relative", "--no-renames", "--no-ext-diff", "--no-textconv"]
    ref = revision.decode().strip()
    tracked = _paths(
        _git(repo, "diff", *options, "--diff-filter=AMT", "--name-only", "-z", ref, "--", ".")
    )
    untracked = set(
        _paths(_git(repo, "ls-files", "--others", "--exclude-standard", "-z", "--", "."))
    )
    deleted = _paths(
        _git(repo, "diff", *options, "--diff-filter=D", "--name-only", "-z", ref, "--", ".")
    )
    hunks = []
    for name in sorted(set(tracked) | untracked):
        try:
            path = source_file(repo, name)
            source, _ = decode_source(name, path.read_bytes())
        except (ValueError, SyntaxError, UnicodeError):
            continue
        lines = source_lines(source)
        if name in untracked:
            if lines:
                hunks.append(Hunk(file=name, start=1, end=len(lines), text=source))
            continue
        patch = _git(repo, "diff", *options, "--no-color", "--unified=0", ref, "--", name)
        for match in _RANGE.finditer(patch):
            start = int(match[3])
            count = int(match[4] or 1)
            old_count = int(match[2] or 1)
            if old_count > count:
                old_start = int(match[1])
                deleted.append(f"{name}:{old_start}-{old_start + old_count - 1}")
            if count:
                hunks.append(
                    Hunk(
                        file=name,
                        start=start,
                        end=start + count - 1,
                        text="".join(lines[start - 1 : start + count - 1]),
                    )
                )
    return DiffScope(hunks, deleted)


async def read_scope(repo: Path, base: str) -> DiffScope:
    return await asyncio.to_thread(_read_scope, Path(repo).resolve(), base)


async def read_hunks(repo: Path, base: str) -> list[Hunk]:
    return (await read_scope(repo, base)).hunks
