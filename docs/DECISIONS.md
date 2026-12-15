# Decisions

Append only. Format: number, date, decision, why, consequences. Any change to a frozen contract in `ARCHITECTURE.md` needs an entry here first.

## D1, 2026-12-15: Python + pytest only for the hackathon
Why: fastest path to a working demo; coverage contexts give us line to test mapping for free.
Consequence: language agnostic design, Python only implementation.

## D2, 2026-12-15: LLM mutants instead of rule based operators
Why: intent aware bugs matter more than operator flips and produce far fewer meaningless mutants.
Consequence: needs a validity check and an equivalence judge; costs model calls, which is fine on cheap open models.

## D3, 2026-12-15: Builder and inspectors are different model families
Why: independent verification; the core software factory pitch.
Consequence: builder runs through Nexus on a frontier model, the swarm runs on Fireworks open models.

## D4, 2026-12-15: Rework orders describe gaps, never patches
Why: the builder must fix the tests, not apply our mutant; avoids leaking bugs into the codebase.

## D5, 2026-12-15: The gate fails open on internal errors
Why: a broken inspector must never trap an agent in a loop. Errors are loud on stderr and in the receipt.
