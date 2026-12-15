from collections import Counter
from random import Random

from andon.models import Mutant, MutantStatus, Style


class Specialists:
    def __init__(self):
        self.weights = {style: 1 / len(Style) for style in Style}

    def update(self, results: list[Mutant]) -> None:
        valid = Counter(
            m.style for m in results if m.status in (MutantStatus.KILLED, MutantStatus.SURVIVED)
        )
        survivors = Counter(m.style for m in results if m.status == MutantStatus.SURVIVED)
        raw = {
            style: (weight + (survivors[style] + 1) / (valid[style] + 2)) / 2
            for style, weight in self.weights.items()
        }
        free = set(raw)
        floored = set()
        while free:
            scale = (1 - 0.05 * len(floored)) / sum(
                value for style, value in raw.items() if style in free
            )
            newly_floored = {style for style in free if raw[style] * scale < 0.05}
            if not newly_floored:
                self.weights = {
                    style: 0.05 if style in floored else value * scale
                    for style, value in raw.items()
                }
                return
            floored.update(newly_floored)
            free.difference_update(newly_floored)

    def choose(self, rng: Random) -> Style:
        return rng.choices(list(self.weights), weights=list(self.weights.values()))[0]
