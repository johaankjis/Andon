import json
import shutil
from pathlib import Path

import httpx
import pytest

from andon import sandbox
from andon.config import Settings
from andon.gate import run_inspection
from andon.llm import Fireworks
from andon.models import Mutant, Verdict
from andon.swarm import live
from andon.swarm.edits import validate_ast_edit

ROOT = Path(__file__).resolve().parents[1]
FILE = "checkout/refunds.py"
ORIGINAL = "    if amount_cents > remaining_cents:\n"
REPLACEMENT = "    if amount_cents < remaining_cents:\n"


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("value = price + 1", "value = price - 2"),
        ("valid = low < price and price < high", "valid = low <= price or price < high"),
        ("total += 1", "total -= 2"),
        ("valid = True", "valid = False"),
    ],
)
def test_structural_ast_accepts_approved_positions(before, after):
    validate_ast_edit(before, after)


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("total = price + 1", "import math\ntotal = price - 1"),
        ("total = price + 1", "total = round(price) - 1"),
        ("total = left + right * 2", "total = left / right * 2"),
        ("total = price + 1", "discount = price - 1"),
        ("total = price + 1", "total = price + 1"),
        ("total = price + 1", "total = price + 1000000000"),
    ],
)
def test_structural_ast_rejects_unapproved_changes(before, after):
    with pytest.raises(ValueError):
        validate_ast_edit(before, after)


async def test_mocked_fireworks_runs_new_mutant_against_real_reviewed_tests(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    from live_smoke import prepare_reviewed_smoke

    repo = tmp_path / "checkout"
    prepare_reviewed_smoke(repo)
    source = repo / FILE
    before = source.read_bytes()
    catalog = json.loads((repo / "mutation_catalog.json").read_text())
    assert not any(item["replacement"] == REPLACEMENT for item in catalog)
    calls = []

    def transport(request):
        prompt = json.loads(request.content)["messages"][0]["content"]
        calls.append(prompt)
        if "equivalent (boolean)" in prompt:
            body = {"equivalent": False, "reason": "The guard rejects different refund amounts"}
        else:
            assert "Verify the refund boundary" in prompt
            assert ORIGINAL.strip() in prompt
            context = json.loads(prompt.split("Input:\n", 1)[1])
            target = next(
                site for site in context["sites"] if site["line"] == 37 and site["token"] == ">"
            )
            body = {
                "edits": [{"site": target["site"], "replacement": "<"}],
                "rationale": "Normal partial refunds are rejected",
            }
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(body)}}]},
        )

    output = tmp_path / "andon"
    settings = Settings(
        inference_mode="live",
        sandbox_backend="reviewed-demo",
        data_dir=output,
        population=1,
        generations=1,
        seed=0,
        fireworks_api_key="mock",
        fireworks_swarm_model="fixture-swarm",
        fireworks_judge_model="fixture-judge",
    )
    monkeypatch.setattr(
        live,
        "Fireworks",
        lambda config: Fireworks(config, transport=httpx.MockTransport(transport)),
    )
    result, receipt = await run_inspection(repo, "HEAD", "Verify the refund boundary", settings)
    assert len(calls) == 2
    assert result.metrics.killed == 1
    assert result.metrics.model_calls == 2
    assert result.verdict == Verdict.PASS
    events = [
        json.loads(line)
        for line in (output / "events" / f"{result.run_id}.jsonl").read_text().splitlines()
    ]
    proposed = next(event["data"] for event in events if event["type"] == "mutant.proposed")
    killed = next(event["data"] for event in events if event["type"] == "mutant.killed")
    assert proposed["replacement"] == REPLACEMENT
    assert any(
        node.endswith("::test_partial_refund_does_not_raise") for node in killed["killed_by"]
    )
    assert receipt.with_suffix(".json").is_file()
    assert source.read_bytes() == before


async def test_override_cannot_admit_changed_checkout_in_live_mode(tmp_path, monkeypatch):
    repo = tmp_path / "checkout"
    shutil.copytree(ROOT / "demo/checkout", repo)
    (repo / "tests" / "test_extra.py").write_text("def test_extra():\n    pass\n")
    digest = sandbox.snapshot(repo, tmp_path / "copy")
    monkeypatch.setenv("ANDON_REVIEWED_DEMO_SHA256", digest)
    assert sandbox.trusted_demo(digest)

    async def forbidden(*_args, **_kwargs):
        raise AssertionError("A changed live snapshot must never start pytest")

    monkeypatch.setattr(sandbox.asyncio, "create_subprocess_exec", forbidden)
    attempt = await sandbox.run_pytest(
        tmp_path,
        digest,
        1,
        coverage=True,
        settings=Settings(inference_mode="live", sandbox_backend="reviewed-demo"),
    )
    assert "built-in reviewed checkout snapshot" in attempt.message


async def test_runner_revalidates_instruction_before_execution(tmp_path, monkeypatch):
    repo = ROOT / "demo/checkout"
    digest = sandbox.snapshot(repo, tmp_path / "copy")
    mutant = Mutant(
        id="test",
        generation=1,
        style="boundary",
        file=FILE,
        line_start=37,
        line_end=37,
        original=ORIGINAL,
        replacement="    if bool(amount_cents) > remaining_cents:\n",
        rationale="Unapproved call",
    )

    async def forbidden(*_args, **_kwargs):
        raise AssertionError("An unapproved mutation must never start pytest")

    monkeypatch.setattr(sandbox, "run_pytest", forbidden)
    before = (repo / FILE).read_text()
    with pytest.raises(ValueError, match="approved instructions"):
        await sandbox.evaluate_mutant(
            repo,
            mutant,
            before.replace(ORIGINAL, mutant.replacement),
            ["tests/test_refunds.py::test_partial_refund_does_not_raise"],
            Settings(inference_mode="live", sandbox_backend="reviewed-demo"),
            expected_digest=digest,
        )
