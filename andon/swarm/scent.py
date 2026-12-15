import random

from andon.models import Hunk, Mutant

Line = tuple[str, int]


class ScentBoard:
    def __init__(self, hunks: list[Hunk]):
        self.values = {
            (hunk.file, line): 0.1 for hunk in hunks for line in range(hunk.start, hunk.end + 1)
        }

    def targets(self, population: int, explore: float, rng: random.Random) -> list[Line]:
        lines = list(self.values)
        if not lines:
            return []
        uniform = round(population * explore)
        targets = rng.choices(lines, k=uniform)
        targets += rng.choices(
            lines,
            weights=[self.values[line] + 0.1 for line in lines],
            k=population - uniform,
        )
        rng.shuffle(targets)
        return targets

    def update(self, survivors: list[Mutant], evaporation: float, deposit: float) -> None:
        for line in self.values:
            self.values[line] *= evaporation
        for mutant in survivors:
            for number in range(mutant.line_start, mutant.line_end + 1):
                line = (mutant.file, number)
                if line in self.values:
                    self.values[line] += deposit

    def event_data(self) -> dict:
        return {"lines": {f"{file}:{line}": value for (file, line), value in self.values.items()}}
