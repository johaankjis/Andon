"""Read current-side Git hunks using paths relative to the inspection root."""

import asyncio
import io
import os
import re
import subprocess
import tokenize
from dataclasses import dataclass, field
from difflib import SequenceMatcher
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
    replacements: list[str] = field(default_factory=list)


def _old_line_groups(
    name: str, start: int, old: list[bytes], new: list[bytes]
) -> tuple[list[str], list[str]]:
    """Pair strongly similar lines, leaving ambiguous old lines as deletions.

    Similarity cannot prove statements have the same role, and a complete
    rewrite may therefore be reported as a deletion.
    """
    # Preserve the established single-line replacement and stub implementation
    # cases. Mixed blocks still require a similarity match for each old line.
    if len(old) == 1 and (
        len(new) == 1 or (new and old[0].lstrip().startswith(b"raise NotImplementedError"))
    ):
        return [], [f"{name}:{start}-{start}"]
    candidates = []
    # Large rewrites are conservatively reported without quadratic comparisons.
    if len(old) * len(new) > 4096 or any(len(line) > 2048 for line in (*old, *new)):
        return [f"{name}:{start}-{start + len(old) - 1}"] if old else [], []
    for i, before in enumerate(old):
        for j, after in enumerate(new):
            matcher = SequenceMatcher(None, before.strip(), after.strip(), autojunk=False)
            if matcher.real_quick_ratio() >= 0.75 and matcher.quick_ratio() >= 0.75:
                ratio = matcher.ratio()
                if ratio >= 0.75:
                    candidates.append((ratio, i, j))
    paired_old: set[int] = set()
    paired_new: set[int] = set()
    for _, i, j in sorted(candidates, key=lambda item: (-item[0], item[1], item[2])):
        if i not in paired_old and j not in paired_new:
            paired_old.add(i)
            paired_new.add(j)

    def ranges(indices: list[int]) -> list[str]:
        result: list[tuple[int, int]] = []
        for index in indices:
            line = start + index
            if result and line == result[-1][1] + 1:
                result[-1] = (result[-1][0], line)
            else:
                result.append((line, line))
        return [f"{name}:{first}-{last}" for first, last in result]

    return (
        ranges([i for i in range(len(old)) if i not in paired_old]),
        ranges(sorted(paired_old)),
    )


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
    replacements = []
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
        matches = list(_RANGE.finditer(patch))
        for index, match in enumerate(matches):
            start = int(match[3])
            count = int(match[4] or 1)
            end = matches[index + 1].start() if index + 1 < len(matches) else len(patch)
            body = patch[match.end() : end].splitlines()
            old = [line[1:] for line in body if line.startswith(b"-")]
            new = [line[1:] for line in body if line.startswith(b"+")]
            removed, replaced = _old_line_groups(name, int(match[1]), old, new)
            deleted.extend(removed)
            replacements.extend(replaced)
            if count:
                hunks.append(
                    Hunk(
                        file=name,
                        start=start,
                        end=start + count - 1,
                        text="".join(lines[start - 1 : start + count - 1]),
                    )
                )
    return DiffScope(hunks, deleted, replacements)


async def read_scope(repo: Path, base: str) -> DiffScope:
    return await asyncio.to_thread(_read_scope, Path(repo).resolve(), base)


async def read_hunks(repo: Path, base: str) -> list[Hunk]:
    return (await read_scope(repo, base)).hunks
