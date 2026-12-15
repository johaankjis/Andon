import subprocess

import pytest

from andon.diff import read_hunks


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True)


async def test_hunks_are_relative_to_subdirectory_with_staged_and_untracked_files(tmp_path):
    git(tmp_path, "init")
    target = tmp_path / "service"
    target.mkdir()
    tracked = target / "with space.py"
    tracked.write_bytes(b"a = 1\r\nb = 2\r\nc = 3\r\nd = 4\r\n")
    (target / ".gitignore").write_text("ignore.py\n")
    (tmp_path / "other.py").write_text("outside = 0\n")
    git(tmp_path, "add", ".")
    git(
        tmp_path,
        "-c",
        "user.name=Tests",
        "-c",
        "user.email=tests@example.test",
        "commit",
        "-m",
        "base",
    )

    tracked.write_bytes(b"a = 10\r\nb = 2\r\nc = 3\r\nd = 4\r\n")
    git(tmp_path, "add", ".")
    tracked.write_bytes(b"a = 10\r\nb = 2\r\nc = 3\r\nd = 40\r\n")
    (target / "new.py").write_bytes("# coding: latin-1\nvalue = 'café'".encode("latin-1"))
    (target / "ignore.py").touch()
    (target / "binary").write_bytes(b"\0\1\2")
    (target / "link.py").symlink_to(tmp_path / "other.py")
    (tmp_path / "other.py").write_text("outside = 10\n")

    result = await read_hunks(target, "HEAD")
    assert [(h.file, h.start, h.end, h.text) for h in result] == [
        ("new.py", 1, 2, "# coding: latin-1\nvalue = 'café'"),
        ("with space.py", 1, 1, "a = 10\r\n"),
        ("with space.py", 4, 4, "d = 40\r\n"),
    ]
    with pytest.raises(ValueError):
        await read_hunks(target, "--help")
