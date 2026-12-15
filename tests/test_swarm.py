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
