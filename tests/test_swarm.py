from andon.models import Hunk, Mutant, MutantStatus, Style
from andon.swarm.scent import ScentBoard
from andon.swarm.specialists import Specialists


def test_scent_evaporates_and_deposits_per_line():
    board = ScentBoard([Hunk(file="x.py", start=1, end=3, text="a\nb\nc\n")])
    mutant = Mutant(
        id="m",
        generation=1,
        style="boundary",
        file="x.py",
        line_start=2,
        line_end=3,
        original="b\nc\n",
        replacement="d\n",
        rationale="example",
        status="survived",
    )
    board.update([mutant], evaporation=0.5, deposit=1)
    assert board.event_data() == {"lines": {"x.py:1": 0.05, "x.py:2": 1.05, "x.py:3": 1.05}}


def test_specialist_floor_and_survival_reward():
    specialists = Specialists()
    mutants = [
        Mutant(
            id=str(index),
            generation=1,
            style=style,
            file="x.py",
            line_start=1,
            line_end=1,
            original="1\n",
            replacement="2\n",
            rationale="example",
            status=MutantStatus.SURVIVED if style == Style.LOGIC else MutantStatus.KILLED,
        )
        for style in Style
        for index in range(40)
    ]
    for _ in range(4):
        specialists.update(mutants)
    assert min(specialists.weights.values()) >= 0.05
    assert abs(sum(specialists.weights.values()) - 1) < 1e-12
    assert max(specialists.weights, key=specialists.weights.get) == Style.LOGIC


def test_empty_review_catalog_has_no_verified_result(tmp_path):
    import asyncio

    from andon.config import Settings
    from andon.coverage_map import CoverageResult
    from andon.swarm.engine import inspect_swarm

    async def emit(*_):
        raise AssertionError("Empty catalog should not emit generation events")

    result = asyncio.run(
        inspect_swarm(
            tmp_path,
            [],
            CoverageResult(),
            "fixture",
            Settings(),
            ultra=True,
            emit=emit,
        )
    )
    assert result.metrics.valid == 0
    assert "No reviewed mutation candidates" in result.message


def test_crossover_uses_surviving_parents_and_respects_population():
    from random import Random

    from andon.config import Settings
    from andon.swarm.catalog import Candidate, LocatedCandidate
    from andon.swarm.engine import plan_generation

    def model(key, status):
        return Mutant(
            id=key,
            generation=1,
            style="boundary",
            file="refunds.py",
            line_start=2,
            line_end=2,
            original="    return cents\n",
            replacement="    return cents + 1\n",
            rationale="fixture",
            status=status,
        )

    candidate = LocatedCandidate(
        key="bred",
        line_start=2,
        line_end=2,
        candidate=Candidate(
            key="bred",
            parents=["a", "b"],
            style="boundary",
            file="refunds.py",
            original="    return cents\n",
            replacement="    return cents + 2\n",
            rationale="fixture",
        ),
    )
    board = ScentBoard([Hunk(file="refunds.py", start=2, end=2, text=candidate.candidate.original)])
    settings = Settings(population=4)
    parents = {"a": model("first", "survived"), "b": model("second", "survived")}
    jobs, targets = plan_generation(
        [candidate],
        parents,
        set(),
        board,
        Specialists(),
        settings,
        Random(2),
        2,
    )
    assert jobs == [(candidate, ["first", "second"])]
    assert len(targets) == 4
    parents["b"] = model("second", "killed")
    jobs, _ = plan_generation(
        [candidate],
        parents,
        set(),
        board,
        Specialists(),
        settings,
        Random(2),
        2,
    )
    assert jobs == []
