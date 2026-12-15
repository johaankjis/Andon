from andon import coverage_map, sandbox
from andon.config import Settings
from andon.models import Hunk


async def test_maps_exact_contexts_and_invalidates_cache_when_tests_change(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    module = repo / "calculator.py"
    module.write_text("def total(amount):\n    return amount + 3\n\ndef unused():\n    return 0\n")
    tests = repo / "test_calculator.py"
    tests.write_text(
        "import pytest\nfrom calculator import total\n\n"
        "@pytest.mark.parametrize('amount', [1, 2], ids=['one::first', 'two'])\n"
        "def test_total(amount):\n    assert total(amount) == amount + 3\n"
    )
    hunks = [
        Hunk(file="calculator.py", start=2, end=2, text="    return amount + 3\n"),
        Hunk(file="calculator.py", start=5, end=5, text="    return 0\n"),
        Hunk(file=tests.name, start=1, end=6, text=tests.read_text()),
    ]
    settings = Settings(data_dir=tmp_path / "data")
    digest = sandbox.snapshot(repo, tmp_path / "snapshot")
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    monkeypatch.setattr(sandbox, "_isolation", lambda _: None)

    result = await coverage_map.collect_coverage(repo, hunks, settings)
    assert result.ok, result.message
    assert result.tests_by_line[("calculator.py", 2)] == [
        "test_calculator.py::test_total[one::first]",
        "test_calculator.py::test_total[two]",
    ]
    assert result.uncovered == ["calculator.py:5"]

    original_runner = coverage_map.run_pytest

    async def unexpected_run(*args, **kwargs):
        raise AssertionError("Cache should reuse the green result")

    monkeypatch.setattr(coverage_map, "run_pytest", unexpected_run)
    assert await coverage_map.collect_coverage(repo, hunks, settings) == result

    monkeypatch.setattr(coverage_map, "run_pytest", original_runner)
    tests.write_text(tests.read_text().replace("== amount + 3", "== amount + 4"))
    monkeypatch.setattr(
        sandbox, "_REVIEWED_DEMO_SHA256", {sandbox.snapshot(repo, tmp_path / "changed")}
    )
    red = await coverage_map.collect_coverage(repo, hunks[:2], settings)
    assert not red.ok
    assert "Baseline tests failed: test_calculator.py::test_total[one::first]" in red.message


async def test_no_tests_produces_failed_baseline(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    digest = sandbox.snapshot(repo, tmp_path / "snapshot")
    monkeypatch.setattr(sandbox, "_REVIEWED_DEMO_SHA256", {digest})
    monkeypatch.setattr(sandbox, "_isolation", lambda _: None)
    result = await coverage_map.collect_coverage(repo, [], Settings(data_dir=tmp_path / "data"))
    assert not result.ok
    assert "no tests" in result.message


def test_live_snapshots_omit_common_credential_locations(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "code.py").write_text("value = 5\n")
    (repo / ".ssh").mkdir()
    (repo / ".ssh" / "key").write_text("fixture")
    (repo / "fixture.pem").write_text("fixture")
    (repo / "credentials.json").write_text("{}")
    source = tmp_path / "snapshot"
    sandbox.snapshot(repo, source, live=True)
    assert sorted(item.name for item in source.iterdir()) == ["code.py"]
