from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from andon.models import Hunk, Style


class Candidate(BaseModel):
    model_config = ConfigDict(extra="ignore")
    file: str
    original: str = Field(min_length=1)
    replacement: str
    rationale: str
    style: Style
    key: str = ""
    parents: list[str] = Field(default_factory=list)
    equivalent: bool = False
    order: str = ""


class LocatedCandidate(BaseModel):
    candidate: Candidate
    key: str
    line_start: int
    line_end: int


def load_catalog(repo: Path, hunks: list[Hunk]) -> list[LocatedCandidate]:
    path = repo / "mutation_catalog.json"
    if not path.is_file():
        return []
    catalog = TypeAdapter(list[Candidate]).validate_json(path.read_bytes())
    located = []
    for number, candidate in enumerate(catalog):
        for hunk in hunks:
            if hunk.file != candidate.file:
                continue
            offset = hunk.text.find(candidate.original)
            if offset < 0 or (offset and hunk.text[offset - 1] != "\n"):
                continue
            start = hunk.start + hunk.text[:offset].count("\n")
            end = start + len(candidate.original.splitlines()) - 1
            if end <= hunk.end:
                located.append(
                    LocatedCandidate(
                        candidate=candidate,
                        key=candidate.key or f"catalog-{number}",
                        line_start=start,
                        line_end=end,
                    )
                )
                break
    if len({item.key for item in located}) != len(located):
        raise ValueError("Mutation catalog keys must be unique")
    return located
