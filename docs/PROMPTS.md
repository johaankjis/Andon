# Prompts

The live swarm uses Fireworks Chat Completions. Generation and rework use
`response_format.type=json_schema`. Equivalence uses `json_object`.
Pydantic validates every response locally.

## Implemented live contract

The generator sends task intent, specialist style, changed code, and any
parent mutations. It also sends numbered sites on covered lines in the
target function. Each site lists its original token and approved
replacements, or marks a decimal literal eligible for a bounded integer
replacement. The response chooses one or two sites with a short rationale.

```json
{"edits":[{"site":1,"replacement":"<="}],"rationale":"Changes an inclusive boundary"}
```

The example illustrates the response shape. The supplied sites determine
the authorized positions and replacements for each request. Andon resolves
the site IDs locally, rejects duplicate or unlisted sites, and verifies the
scope, rendered syntax and full AST. Edits span at most three lines. A
two-parent crossover requires an edit in each parent's region. Previous
receipts store the rendered mutation and use the existing replay checks.

`FIREWORKS_GENERATION_REASONING_EFFORT` optionally sends `none` or `low` on
generation requests. Omitting it uses the provider default. Thinking-only
deployments may reject `none`. `FIREWORKS_JUDGE_REASONING_EFFORT` optionally
sends `medium` or `high` on equivalence requests only. Nexus Auto can route
these requests to models with different effort mappings. The live low-effort
verification and model mix are recorded in the morning handoff.

Rework requests ask for exactly one string field, `order`, with an example.
The response schema rejects extra fields. An invalid or unavailable response
uses a deterministic order built from the validated edit, its original code and
the covering tests. The request carries the same facts and omits the generator's
rationale. An accepted model order is appended to those facts as a suggested test.
When a simple guard changes between strict and inclusive, Andon derives the original
result at equality from the syntax tree and sends that order without a model call.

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
