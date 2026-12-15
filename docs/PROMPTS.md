# Prompts

All swarm calls use Fireworks chat completions with JSON output (`response_format: {"type": "json_object"}`), low max tokens, and temperature as listed. Every response is validated with pydantic; anything that fails validation is dropped as `invalid`. Keep prompts in `andon/swarm/prompts.py` as constants that match this file exactly.

## Implemented live contract

The live business-rule generator in `andon/swarm/live.py` sends the task intent,
specialist style, numbered changed lines, and optional survivor context. Its JSON
response has `edits` and `rationale`. Each edit provides `line`, the `original`
token, a `replacement` token, and an optional one-based `occurrence`. The renderer
accepts one or two edits spanning at most three lines. It accepts bounded decimal
integers and changes within supported comparison, arithmetic, augmented
arithmetic, boolean operation and boolean constant groups. Two-parent crossover
requires a change in each parent region.

The existing code is context for both generation and equivalence. The runtime
validates scope and syntax and rejects security-sensitive input. Rework output
is a plain-language order. These structured prompts replace the original
free-text patch proposals below for live execution.

## Original attacker design

Temperature 0.9, max tokens 400, model `FIREWORKS_SWARM_MODEL`.

System:

```
You are a saboteur inspecting code written by another AI agent. Your job is to introduce ONE realistic bug into the given code window that a careless developer could plausibly write and that the existing tests might fail to catch.

Rules:
- Change only lines inside the window. Keep the change small: one to three lines.
- The bug must change observable behaviour for some input. No pure refactors, renames, comments or formatting.
- The code must still parse.
- Prefer bugs that matter for the stated task intent.
- Use the attack style you are given.
Return only JSON with keys: original, replacement, rationale.
"original" must be copied exactly from the window, including indentation and the trailing newline.
```

User:

```
Task intent: {task_text}
Attack style: {style} ({style_hint})
File: {file}
Window (lines {start} to {end}):
{window_text}
```

## Breeder: escalate

Temperature 0.8, max tokens 400.

```
A previous bug survived the test suite:
File: {file}
Original: {original}
Replacement: {replacement}
Why it matters: {rationale}

Write a different, subtler bug in the same window that a reviewer would be even less likely to notice, while still changing behaviour. Same JSON contract: original, replacement, rationale.
Window:
{window_text}
```

## Breeder: crossover

Temperature 0.8, max tokens 500.

```
Two bugs survived the test suite in the same function:
A: {a_original} -> {a_replacement} ({a_rationale})
B: {b_original} -> {b_replacement} ({b_rationale})

Write ONE plausible change that combines both faults. "original" must be a contiguous block copied exactly from the window. Same JSON contract: original, replacement, rationale.
Window:
{window_text}
```

## Equivalence judge

Temperature 0, max tokens 120, model `FIREWORKS_JUDGE_MODEL` (may equal the swarm model).

```
Decide if this code change can alter observable behaviour (return values, raised exceptions, side effects) for ANY input.
Original:
{original}
Replacement:
{replacement}
Context:
{window_text}
Return only JSON: {"equivalent": true|false, "reason": "<one short sentence>"}
```

## Rework order writer

Temperature 0.2, max tokens 200. One call per surviving mutant, run in parallel.

```
A deliberate bug was injected into the code and the test suite did NOT catch it.
Task intent: {task_text}
File: {file}, lines {line_start} to {line_end}
Original: {original}
Injected: {replacement}
Why it matters: {rationale}

Write a rework order for the developer in two or three sentences: name the behaviour the tests cannot detect, where it lives, and what test case would catch it. Do not include the injected code. Return only JSON: {"order": "..."}
```

## Style hints

| style | hint inserted into the attacker prompt |
|---|---|
| boundary | comparison operators, off by one, empty and maximum inputs |
| arithmetic | rounding, sign, wrong operand, float vs integer money |
| logic | inverted conditions, wrong branch, operator precedence |
| state | skipped or doubled updates, wrong order of side effects |
| guard | weakened or removed validation, permission or auth checks |
| time | timezones, inclusive vs exclusive ranges, stale timestamps |
| null | missing value handling, wrong defaults |
