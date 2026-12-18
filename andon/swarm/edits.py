"""Render bounded, model-selected business-rule expression edits."""

import ast
import io
import re
import tokenize
from collections import Counter
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from andon.diff import source_lines
from andon.models import Hunk, Mutant

# Replacements only affect existing operators and numeric constants.
_OPERATORS = (
    frozenset(("<", "<=", ">", ">=", "==", "!=")),
    frozenset(("+", "-", "*", "/", "//", "%")),
    frozenset(("and", "or")),
    frozenset(("+=", "-=", "*=", "/=", "//=", "%=")),
    frozenset(("True", "False")),
)
_DECIMAL = re.compile(r"(?:0|[1-9][0-9]{0,8})")
_AST_OPERATORS = (
    (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq),
    (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod),
    (ast.And, ast.Or),
)
_SECURITY = re.compile(
    r"\b(?:auth\w*|access[_ -]?control|password\w*|credential\w*|crypto\w*|"
    r"encrypt\w*|decrypt\w*|permission\w*|privilege\w*|secret\w*|session\w*|"
    r"signature\w*|exploit\w*|vulnerab\w*|sanitiz\w*|injection|token\w*|"
    r"security|sandbox|rate[_ -]?limit\w*|csrf\w*|xss\w*|sql\w*|subprocess)\b",
    re.IGNORECASE,
)


class Atom(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    line: int = Field(ge=1)
    original: str = Field(min_length=1, max_length=12)
    replacement: str = Field(min_length=1, max_length=12)
    occurrence: int = Field(default=1, ge=1, le=12)


class EditProposal(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    edits: list[Atom] = Field(min_length=1, max_length=2)
    rationale: str = Field(min_length=1, max_length=240)


class SiteEdit(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    site: int = Field(ge=1)
    replacement: str = Field(min_length=1, max_length=12)


class MutationPlan(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    edits: list[SiteEdit] = Field(min_length=1, max_length=2)
    rationale: str = Field(min_length=1, max_length=240)


@dataclass(frozen=True)
class MutationSite:
    line: int
    token: str
    occurrence: int
    allowed: tuple[str, ...] | None


def _operator_replacements(token: str) -> tuple[str, ...]:
    return next((tuple(sorted(group - {token})) for group in _OPERATORS if token in group), ())


def mutation_sites(window: Hunk, eligible_lines: set[int]) -> list[MutationSite]:
    sites = []
    for number, line in enumerate(source_lines(window.text), start=window.start):
        if number not in eligible_lines:
            continue
        counts: Counter[str] = Counter()
        for parsed in _tokens(line):
            token = parsed.string
            counts[token] += 1
            replacements = _operator_replacements(token)
            if counts[token] <= 12 and (replacements or _DECIMAL.fullmatch(token)):
                sites.append(MutationSite(number, token, counts[token], replacements or None))
    return sites


class MutationSiteError(ValueError):
    def __init__(self, message: str, category: str):
        super().__init__(message)
        self.category = category


def resolve_plan(plan: MutationPlan, sites: list[MutationSite]) -> EditProposal:
    if len({edit.site for edit in plan.edits}) != len(plan.edits):
        raise MutationSiteError("Mutation references the same site more than once", "repeated_site")
    edits = []
    for selection in plan.edits:
        if not 1 <= selection.site <= len(sites):
            raise MutationSiteError("Mutation references an unknown site", "unknown_site")
        target = sites[selection.site - 1]
        if not allowed_atom(target.token, selection.replacement):
            raise MutationSiteError(
                "Mutation uses a replacement outside the site's allowed choices",
                "disallowed_replacement",
            )
        edits.append(
            Atom(
                line=target.line,
                original=target.token,
                occurrence=target.occurrence,
                replacement=selection.replacement,
            )
        )
    return EditProposal(edits=edits, rationale=plan.rationale)


def within_business_scope(*values: str) -> bool:
    return not any(_SECURITY.search(value.replace("_", " ")) for value in values)


def _tokens(line: str) -> list[tokenize.TokenInfo]:
    # Parentheses on an individual physical line can be incomplete.
    tokens = []
    stream = tokenize.generate_tokens(io.StringIO(line).readline)
    try:
        for token in stream:
            if token.type in (tokenize.OP, tokenize.NUMBER, tokenize.NAME, tokenize.STRING):
                tokens.append(token)
    except tokenize.TokenError:
        pass
    return tokens


def allowed_atom(original: str, replacement: str) -> bool:
    if original == replacement:
        return False
    if any({original, replacement} <= group for group in _OPERATORS):
        return True
    return bool(_DECIMAL.fullmatch(original) and _DECIMAL.fullmatch(replacement))


def validate_ast_edit(original: str, replacement: str) -> None:
    """Admit one or two operator or literal changes while preserving AST positions."""

    def compare(before, after) -> int:
        if type(before) is not type(after):
            if any(
                isinstance(before, group) and isinstance(after, group) for group in _AST_OPERATORS
            ):
                return 1
            raise ValueError("Mutation changes an unapproved AST node")
        if isinstance(before, ast.Constant):
            if before.kind != after.kind:
                raise ValueError("Mutation changes an unapproved AST literal field")
            if type(before.value) is type(after.value) and before.value == after.value:
                return 0
            if (
                type(before.value) is type(after.value)
                and type(before.value) in (int, bool)
                and allowed_atom(str(before.value), str(after.value))
            ):
                return 1
            raise ValueError("Mutation changes an unapproved AST literal")
        if isinstance(before, ast.AST):
            return sum(
                compare(value, getattr(after, name)) for name, value in ast.iter_fields(before)
            )
        if isinstance(before, list):
            if len(before) != len(after):
                raise ValueError("Mutation changes the AST structure")
            return sum(compare(left, right) for left, right in zip(before, after, strict=True))
        if before != after:
            raise ValueError("Mutation changes an unapproved AST field")
        return 0

    if not 1 <= compare(ast.parse(original), ast.parse(replacement)) <= 2:
        raise ValueError("Mutation must change one or two approved AST positions")


def _locations(line: str, line_edits: list[Atom]) -> list[tuple[int, int, str]]:
    tokens = _tokens(line)
    locations = []
    for edit in line_edits:
        if not allowed_atom(edit.original, edit.replacement):
            raise ValueError("The edit is outside the business-rule operator grammar")
        matches = [token for token in tokens if token.string == edit.original]
        if len(matches) < edit.occurrence:
            raise ValueError("The requested token is absent from the changed line")
        token = matches[edit.occurrence - 1]
        locations.append((token.start[1], token.end[1], edit.replacement))
    if len({start for start, _, _ in locations}) != len(locations):
        raise ValueError("A token can be edited only once")
    return sorted(locations, reverse=True)


def render_edit(window: Hunk, proposal: EditProposal) -> tuple[int, int, str, str]:
    edits = proposal.edits
    first = min(edit.line for edit in edits)
    last = max(edit.line for edit in edits)
    if not window.start <= first <= last <= window.end or last - first > 2:
        raise ValueError("The edit must remain within three changed lines of its target")
    source = source_lines(window.text)
    original = source[first - window.start : last - window.start + 1]
    patched = list(original)
    for line_number in {edit.line for edit in edits}:
        index = line_number - first
        line = patched[index]
        for start, end, value in _locations(
            line, [item for item in edits if item.line == line_number]
        ):
            line = line[:start] + value + line[end:]
        patched[index] = line
    return first, last, "".join(original), "".join(patched)


def admit_prior(mutant: Mutant, window: Hunk) -> Mutant | None:
    """Re-locate a previous receipt edit and enforce the current grammar."""
    original_lines = source_lines(mutant.original)
    replacement_lines = source_lines(mutant.replacement)
    source = source_lines(window.text)
    width = len(original_lines)
    if not 1 <= width <= 3 or width != len(replacement_lines):
        return None
    indices = [i for i in range(len(source) - width + 1) if source[i : i + width] == original_lines]
    if len(indices) != 1:
        return None
    first = window.start + indices[0]
    edits = []
    for line, (original, replacement) in enumerate(
        zip(original_lines, replacement_lines, strict=True), first
    ):
        left, right = _tokens(original), _tokens(replacement)
        if len(left) != len(right):
            return None
        counts: Counter[str] = Counter()
        for old, new in zip(left, right, strict=True):
            counts[old.string] += 1
            if old.string != new.string:
                edits.append(
                    Atom(
                        line=line,
                        original=old.string,
                        replacement=new.string,
                        occurrence=counts[old.string],
                    )
                )
    try:
        _, last, _, patched = render_edit(
            window, EditProposal(edits=edits, rationale=mutant.rationale)
        )
    except ValueError:
        return None
    if patched != mutant.replacement:
        return None
    return mutant.model_copy(update={"line_start": first, "line_end": last, "parent_ids": []})
