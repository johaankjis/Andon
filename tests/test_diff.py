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


async def test_scope_preserves_deleted_file_and_old_side_only_hunk(tmp_path):
    from andon.diff import read_scope

    git(tmp_path, "init")
    kept = tmp_path / "keep.py"
    removed = tmp_path / "remove.py"
    kept.write_text("a = 1\nb = 2\nc = 3\nd = 4\n")
    removed.write_text("removed = True\n")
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
    kept.write_text("a = 1\nc = 3\nd = 5\n")
    removed.unlink()
    scope = await read_scope(tmp_path, "HEAD")
    assert scope.deleted == ["remove.py", "keep.py:2-2"]
    assert [(hunk.file, hunk.start, hunk.text) for hunk in scope.hunks] == [
        ("keep.py", 3, "d = 5\n"),
    ]


async def test_mixed_hunks_pair_replacements_and_report_unpaired_deletions(tmp_path):
    from andon.diff import DiffScope, read_scope

    git(tmp_path, "init")
    source = tmp_path / "module.py"
    source.write_text(
        "def calculate(value):\n"
        "    validate_permission(value)\n"
        "    result = value + 10\n"
        "    audit_transaction(value)\n"
        "    return result\n"
        "\n"
        "unchanged = True\n"
        "\n"
        "setting = 100\n"
    )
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
    source.write_text(
        "def calculate(value):\n"
        "    result = value + 20\n"
        "    added = True\n"
        "    return result\n"
        "\n"
        "unchanged = True\n"
        "\n"
        "setting = 200\n"
    )
    scope = await read_scope(tmp_path, "HEAD")
    assert scope.deleted == ["module.py:2-2", "module.py:4-4"]
    assert scope.replacements == ["module.py:3-3", "module.py:9-9"]
    assert [(h.start, h.end, h.text) for h in scope.hunks] == [
        (2, 3, "    result = value + 20\n    added = True\n"),
        (8, 8, "setting = 200\n"),
    ]
    assert DiffScope([], []).replacements == []


async def test_rename_is_scoped_as_deletion_and_addition(tmp_path):
    from andon.diff import read_scope

    git(tmp_path, "init")
    target = tmp_path / "target"
    target.mkdir()
    (target / "old.py").write_text("value = 1\n")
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
    (target / "old.py").rename(target / "new.py")
    git(tmp_path, "add", "-A")
    scope = await read_scope(target, "HEAD")
    assert scope.deleted == ["old.py"]
    assert scope.replacements == []
    assert [(h.file, h.text) for h in scope.hunks] == [("new.py", "value = 1\n")]
