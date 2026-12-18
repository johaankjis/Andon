import asyncio
import json

import httpx
import pytest

from andon.config import Settings
from andon.coverage_map import CoverageResult
from andon.llm import Fireworks
from andon.models import Hunk, MutantStatus
from andon.swarm import live
from andon.swarm.edits import Atom, EditProposal, render_edit
from andon.swarm.engine import inspect_swarm

SOURCE = "def total(cents):\n    if cents > 100:\n        return cents + 10\n    return cents\n"


def test_render_typed_edit_rejects_inserted_call():
    window = Hunk(file="totals.py", start=2, end=2, text="    if cents > 100:\n")
    valid = Atom(line=2, original="100", replacement="109")
    assert render_edit(
        window, EditProposal(edits=[valid], rationale="A higher order threshold")
    ) == (
        2,
        2,
        window.text,
        "    if cents > 109:\n",
    )
    with pytest.raises(ValueError, match="grammar"):
        render_edit(
            window,
            EditProposal(edits=[valid.model_copy(update={"replacement": "f()"})], rationale="Bad"),
        )


async def test_live_generation_and_crossover_from_mocked_fireworks(tmp_path, monkeypatch):
    target = tmp_path / "totals.py"
    target.write_text(SOURCE)
    hunk = Hunk(
        file=target.name, start=2, end=3, text="    if cents > 100:\n        return cents + 10\n"
    )
    coverage = CoverageResult(
        tests_by_line={(target.name, line): ["test_totals.py::test_total"] for line in (2, 3)}
    )
    settings = Settings(
        inference_mode="live",
        population=2,
        generations=2,
        breed_share=0.5,
        live_rework_request_limit=1,
        fireworks_api_key="test",
        fireworks_swarm_model="fixture-sw",
        fireworks_judge_model="fixture-j",
    )
    fresh = 0
    calls = []
    events = []
    evaluated = []

    def transport(request):
        nonlocal fresh
        payload = json.loads(request.content)
        prompt = payload["messages"][0]["content"]
        calls.append(prompt)
        if "equivalent (boolean)" in prompt:
            result = {"equivalent": False, "reason": "Different output"}
        elif "plain-language" in prompt:
            result = {"order": "Check the different order threshold with a regression test."}
        elif '"parents": [{' in prompt:
            result = {
                "edits": [
                    {"line": 2, "original": "100", "replacement": "125"},
                    {"line": 3, "original": "10", "replacement": "15"},
                ],
                "rationale": "Raises the threshold and surcharge",
            }
        else:
            fresh += 1
            result = {
                "edits": [
                    {
                        "line": 2 if fresh == 1 else 3,
                        "original": "100" if fresh == 1 else "10",
                        "replacement": "109" if fresh == 1 else "11",
                    }
                ],
                "rationale": "Adjusts an order amount",
            }
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": json.dumps(result)}}],
                "usage": {"prompt_tokens": 2, "completion_tokens": 3},
            },
        )

    async def evaluate(
        _repo, mutant, patched, _tests, _settings, *, reviewed, timings, expected_digest
    ):
        assert reviewed is False
        assert target.read_text() == SOURCE
        evaluated.append(patched)
        return mutant.model_copy(
            update={
                "status": MutantStatus.SURVIVED if mutant.generation == 1 else MutantStatus.KILLED,
            }
        )

    async def emit(kind, data):
        events.append((kind, data))

    monkeypatch.setattr(
        live,
        "Fireworks",
        lambda config: Fireworks(config, transport=httpx.MockTransport(transport)),
    )
    monkeypatch.setattr(live, "evaluate_mutant", evaluate)

    result = await inspect_swarm(
        tmp_path, [hunk], coverage, "Adjust order surcharge", settings, ultra=True, emit=emit
    )
    assert result.metrics.survived == 2
    assert result.metrics.killed == 1
    assert result.metrics.model_calls > 4
    assert not result.message
    assert any(len(mutant.parent_ids) == 2 for mutant in result.mutants)
    assert any("cents > 125" in patched and "cents + 15" in patched for patched in evaluated)
    assert any(kind == "scent.updated" for kind, _ in events)
    assert sum("plain-language" in call for call in calls) == 1
    assert result.orders == [
        "Check the different order threshold with a regression test.",
        "Add a regression test in totals.py for this behavior: Adjusts an order amount",
    ]
    assert any(
        kind == "mutant.rejected" and data.get("detail") == "duplicate" for kind, data in events
    )
    assert any("Adjust order surcharge" in call for call in calls)


async def test_generation_deadline_cancels_model_and_returns_unverified_result(
    tmp_path, monkeypatch
):
    target = tmp_path / "totals.py"
    target.write_text(SOURCE)
    hunk = Hunk(file=target.name, start=2, end=2, text="    if cents > 100:\n")
    coverage = CoverageResult(tests_by_line={(target.name, 2): ["test_totals.py::test_total"]})
    settings = Settings(
        inference_mode="live",
        population=1,
        generations=2,
        gen_deadline_ms=40,
        fireworks_api_key="test",
        fireworks_swarm_model="fixture-sw",
        fireworks_judge_model="fixture-j",
    )
    cancelled = asyncio.Event()

    async def transport(_request):
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    async def emit(*_):
        pass

    monkeypatch.setattr(
        live,
        "Fireworks",
        lambda config: Fireworks(config, transport=httpx.MockTransport(transport)),
    )
    result = await inspect_swarm(
        tmp_path, [hunk], coverage, "Order threshold", settings, ultra=True, emit=emit
    )
    assert cancelled.is_set()
    assert result.metrics.attacks == 1
    assert result.metrics.valid == 0
    assert "Incomplete live inspection" in result.message
