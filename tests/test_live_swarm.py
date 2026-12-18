import asyncio
import json

import httpx
import pytest

from andon.config import Settings
from andon.coverage_map import CoverageResult
from andon.llm import Fireworks
from andon.models import Hunk, MutantStatus
from andon.swarm import live
from andon.swarm.edits import (
    Atom,
    EditProposal,
    MutationPlan,
    mutation_sites,
    render_edit,
    resolve_plan,
)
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


@pytest.mark.parametrize("invalid_rework", [False, True])
async def test_live_generation_and_crossover_from_mocked_fireworks(
    tmp_path, monkeypatch, invalid_rework
):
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
        fireworks_generation_reasoning_effort="low",
        fireworks_judge_reasoning_effort="high",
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
            assert payload["reasoning_effort"] == "high"
            result = {"equivalent": False, "reason": "Different output"}
        elif "plain-language" in prompt:
            assert "reasoning_effort" not in payload
            schema = payload["response_format"]
            assert schema["type"] == "json_schema"
            rework_schema = schema["json_schema"]["schema"]
            assert rework_schema["required"] == ["order"]
            assert not rework_schema["additionalProperties"]
            assert 'Example: {"order":' in prompt
            result = {"order": "Check the different order threshold with a regression test."}
            if invalid_rework:
                result["extra"] = "Rejected even alongside a valid order"

        else:
            assert payload["response_format"]["type"] == "json_schema"
            assert payload["reasoning_effort"] == "low"
            context = json.loads(prompt.split("Input:\n", 1)[1])
            sites = {entry["token"]: entry["site"] for entry in context["sites"]}
            if context["parents"]:
                edits = [
                    {"site": sites["100"], "replacement": "125"},
                    {"site": sites["10"], "replacement": "15"},
                ]
            else:
                fresh += 1
                edits = [
                    {
                        "site": sites["100"] if fresh == 1 else sites["10"],
                        "replacement": "109" if fresh == 1 else "11",
                    }
                ]
            result = {"edits": edits, "rationale": "Adjusts an order amount"}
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
    fallback = "Add a regression test in totals.py for this behavior: Adjusts an order amount"
    model_order = "Check the different order threshold with a regression test."
    assert result.orders == [fallback if invalid_rework else model_order, fallback]
    rework = [
        request
        for request in result.metrics.inference_requests
        if request.response_schema == "Rework"
    ]
    assert len(rework) == 1
    assert rework[0].failure_category == ("schema" if invalid_rework else None)
    if invalid_rework:
        assert rework[0].validation_errors == [{"code": "extra_forbidden", "path": "<unknown>"}]
    duplicates = [
        data
        for kind, data in events
        if kind == "mutant.rejected" and data.get("detail") == "duplicate"
    ]
    assert len(duplicates) == 1
    assert duplicates[0]["duplicate_of"] in {mutant.id for mutant in result.mutants}
    scheduled = {
        job["id"]: job for kind, data in events if kind == "gen.started" for job in data["jobs"]
    }
    for mutant in result.mutants:
        assert scheduled[mutant.id]["parent_ids"] == mutant.parent_ids
        assert scheduled[mutant.id]["style"] == mutant.style
    generation_by_id = {
        job["id"]: data["generation"]
        for kind, data in events
        if kind == "gen.started"
        for job in data["jobs"]
    }
    assert generation_by_id[duplicates[0]["id"]] == 2
    assert generation_by_id[duplicates[0]["duplicate_of"]] == 1
    assert any("Adjust order surcharge" in call for call in calls)
    assert [data["validation"] for kind, data in events if kind == "gen.finished"] == [
        {"schema": 2, "site": 2, "ast": 2}
    ] * 2
    assert all(request.mutation_id for request in result.metrics.inference_requests)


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


def test_mutation_sites_ignore_uncovered_lines_and_strings():
    window = Hunk(
        file="totals.py",
        start=3,
        end=5,
        text='    a = 10 + 10 # + 50\n    note = "1 + 5"\n    b = 9\n',
    )
    sites = mutation_sites(window, {3, 4})
    assert [(site.line, site.token, site.occurrence) for site in sites] == [
        (3, "10", 1),
        (3, "+", 1),
        (3, "10", 2),
    ]
    plan = MutationPlan.model_validate(
        {"edits": [{"site": 3, "replacement": "11"}], "rationale": "Raises the second amount"}
    )
    assert render_edit(window, resolve_plan(plan, sites))[3] == "    a = 10 + 11 # + 50\n"


@pytest.mark.parametrize(
    ("site", "replacement", "message"),
    [
        (9, "-", "unknown site"),
        (1, "calculate()", "allowed choices"),
        (1, "**", "allowed choices"),
    ],
)
def test_mutation_plan_rejects_unlisted_sites_and_transformations(site, replacement, message):
    window = Hunk(file="totals.py", start=1, end=1, text="total = first + second\n")
    plan = MutationPlan.model_validate(
        {"edits": [{"site": site, "replacement": replacement}], "rationale": "Fixture"},
    )
    with pytest.raises(ValueError, match=message):
        resolve_plan(plan, mutation_sites(window, {1}))
