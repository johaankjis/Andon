import json

import pytest

from andon import sandbox
from andon.config import Settings
from andon.models import Hunk, Mutant, MutantStatus, Style

SOURCE = "def refund(amount):\n    return amount + 1\n"


@pytest.fixture
def fixture(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    checkout = repo / "checkout"
    checkout.mkdir()
    (checkout / "refunds.py").write_text(SOURCE)
    mutant = Mutant(
        id="sample",
        generation=1,
        style=Style.ARITHMETIC,
        file="checkout/refunds.py",
        line_start=2,
        line_end=2,
        original="    return amount + 1\n",
        replacement="    return amount + 2\n",
        rationale="Adds another cent",
    )
    fields = {"file", "original", "replacement", "rationale", "style"}
    (repo / "mutation_catalog.json").write_text(
        json.dumps([mutant.model_dump(mode="json", include=fields)])
    )
    hunk = Hunk(file=mutant.file, start=2, end=2, text=mutant.original)
    monkeypatch.setattr(sandbox, "_isolation", lambda _: None)
    monkeypatch.delenv("ANDON_REVIEWED_DEMO_SHA256", raising=False)
    return repo, mutant, hunk


def test_validation_uses_exact_scope_and_full_source_ast(fixture):
    repo, mutant, hunk = fixture
    assert sandbox.validate_mutant(repo, [hunk], mutant) == SOURCE.replace(
        mutant.original,
        mutant.replacement,
    )
    for change in (
        {"file": "../refunds.py"},
        {"line_start": 1},
        {"original": "return amount + 1"},
        {"replacement": "    return (\n"},
        {"replacement": mutant.original},
    ):
        with pytest.raises(ValueError):
            sandbox.validate_mutant(repo, [hunk], mutant.model_copy(update=change))

    path = repo / mutant.file
    path.write_text(SOURCE + SOURCE)
    with pytest.raises(ValueError, match="exactly once"):
        sandbox.validate_mutant(repo, [hunk], mutant)
    path.unlink()
    (repo / "outside.py").write_text(SOURCE)
    path.symlink_to(repo / "outside.py")
    with pytest.raises(ValueError, match="Symlink"):
        sandbox.validate_mutant(repo, [hunk], mutant)


async def test_evaluation_reports_exact_failed_node_ids_and_sanitizes_env(
    fixture, tmp_path, monkeypatch
):
    repo, mutant, hunk = fixture
    (repo / "test_refunds.py").write_text(
        "import os\nimport pytest\nfrom checkout.refunds import refund\n"
        "@pytest.mark.parametrize('amount', [4], ids=['four::cents'])\n"
        "def test_strong(amount):\n    assert refund(amount) == 5\n"
        "def test_weak():\n"
        "    assert 'ANDON_TEST_SENTINEL' not in os.environ\n"
        "    assert refund(4) > 0\n"
    )
    monkeypatch.setenv("ANDON_TEST_SENTINEL", "canary")
    digest = sandbox.snapshot(repo, tmp_path / "snapshot")
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    patched = sandbox.validate_mutant(repo, [hunk], mutant)
    failed = "test_refunds.py::test_strong[four::cents]"
    weak = "test_refunds.py::test_weak"

    for tests, expected, killed_by in (
        ([weak, failed], MutantStatus.KILLED, [failed]),
        ([weak], MutantStatus.SURVIVED, []),
        ([], MutantStatus.ERROR, []),
        (["test_refunds.py::missing"], MutantStatus.ERROR, []),
    ):
        result = await sandbox.evaluate_mutant(
            repo,
            mutant,
            patched,
            tests,
            Settings(),
            reviewed=True,
        )
        assert (result.status, result.killed_by) == (expected, killed_by)
    assert (repo / mutant.file).read_text() == SOURCE


async def test_rejects_untrusted_snapshots_and_inexact_catalog_matches(
    fixture, tmp_path, monkeypatch
):
    repo, mutant, hunk = fixture
    (repo / "test_refunds.py").write_text("def test_refund():\n    assert True\n")
    digest = sandbox.snapshot(repo, tmp_path / "snapshot")
    patched = sandbox.validate_mutant(repo, [hunk], mutant)

    async def unexpected_run(*args, **kwargs):
        raise AssertionError("An unreviewed or altered fixture must not launch pytest")

    monkeypatch.setattr(sandbox, "run_pytest", unexpected_run)
    tests = ["test_refunds.py::test_refund"]
    assert (
        await sandbox.evaluate_mutant(
            repo,
            mutant,
            patched,
            tests,
            Settings(),
            reviewed=True,
        )
    ).status == MutantStatus.ERROR
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    false_candidate = mutant.model_copy(update={"rationale": "A different catalog entry"})
    for candidate, text, reviewed in (
        (false_candidate, patched, True),
        (mutant, patched + "# altered patch", True),
        (mutant, patched, False),
    ):
        result = await sandbox.evaluate_mutant(
            repo,
            candidate,
            text,
            tests,
            Settings(),
            reviewed=reviewed,
        )
        assert result.status == MutantStatus.ERROR


@pytest.mark.parametrize(
    "body,timeout",
    [
        ("import time\ndef test_delayed():\n    time.sleep(10)\n", 0.2),
        (
            (
                "import pytest\n@pytest.fixture\ndef bad_setup():\n    raise RuntimeError()\n"
                "def test_delayed(bad_setup):\n    pass\n"
            ),
            5,
        ),
        ("import pytest\ndef test_delayed():\n    pytest.skip('skipped')\n", 5),
    ],
)
async def test_timeout_setup_failure_and_skip_are_errors(
    fixture, tmp_path, monkeypatch, body, timeout
):
    repo, mutant, hunk = fixture
    (repo / "test_refunds.py").write_text(body)
    digest = sandbox.snapshot(repo, tmp_path / "snapshot")
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    result = await sandbox.evaluate_mutant(
        repo,
        mutant,
        sandbox.validate_mutant(repo, [hunk], mutant),
        ["test_refunds.py::test_delayed"],
        Settings(test_timeout_s=timeout),
        reviewed=True,
    )
    assert result.status == MutantStatus.ERROR
    assert not result.killed_by


def test_snapshot_rejects_symlink_directories(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "private.txt").write_text("fixture")
    (repo / "linked-directory").symlink_to(outside, target_is_directory=True)
    target = tmp_path / "snapshot"
    with pytest.raises(ValueError, match="Unsupported workspace entry: linked-directory"):
        sandbox.snapshot(repo, target)
    assert not (target / "linked-directory").exists()


@pytest.mark.parametrize(
    "reports,code,message",
    [
        (b"[]", 0, "malformed test reports"),
        (b"[0, [[1, null, {}, false]]]", 0, "malformed test reports"),
        (b"[0, []]", 1, "exit code did not match"),
        (None, 2, "infrastructure failed"),
        (None, 5, "found no tests"),
        (None, -9, "infrastructure failed"),
    ],
)
def test_unverified_process_results_remain_errors(reports, code, message):
    result = sandbox._test_result(reports, code, ["test_refunds.py::test_refund"])
    assert message in result.message
    assert not result.passed and not result.failed
