# Product

## One liner

Andon is the quality inspection station for software factories: a swarm of fast open models that attacks every agent written change and stops the line when the tests cannot catch it.

## Problem

Coding agents now produce code faster than people can review it, so teams are moving toward software factories where agents write, test and ship with little or no human reading the diff. The weak point is verification:

* A green suite proves the tests passed, not that they can detect anything. Agents often write tests that exercise code without asserting much.
* When the same kind of system writes the code and judges it, the blind spots ship together.
* Classic mutation testing would expose weak tests, but it is slow, purely syntactic (flip `<` to `<=`) and floods you with meaningless mutants, so nobody runs it inside an agent loop.

In regulated domains like healthcare payments, an unread refund calculation that ships with weak tests is real money and real compliance risk.

## User

Primary: an engineering team running coding agents (Claude Code, Codex, OpenCode) with some level of autonomy, from "agent opens PRs" up to a full software factory.

Their job to be done: "Let my agents ship without me reading every diff, and give me proof the tests would have caught a bad change."

## What Andon does

1. **Trigger.** The builder agent finishes (Claude Code Stop hook, or `andon gate` in any pipeline).
2. **Scope.** Andon reads the task description and the diff, and maps changed lines to the tests that cover them.
3. **Attack.** A swarm of fast open model calls proposes realistic, intent aware bugs in the changed lines.
4. **Swarm behaviour.** Survivors mark their lines on a shared scent board; later waves concentrate there. Survivors breed harder bugs. Attack styles that keep surviving get more copies.
5. **Judge.** Each valid mutant is applied in a sandbox and only the relevant tests are rerun.
6. **Andon cord.** If any mutant survives, the line stops and survivors go back to the builder as rework orders ("your tests cannot tell if a discount exceeds the order total").
7. **Ship or escalate.** Clean changes ship with a receipt. After two rework rounds without a clean result, Andon escalates to a human (the "dim factory" model: people only where they matter).

## Non goals for the hackathon

* Languages other than Python (the design is language agnostic; the demo is Python + pytest).
* Full CI integration beyond a CLI exit code.
* A defender swarm that writes tests automatically. This is a stretch goal (T12); the builder agent writes the tests.

## Why it fits this hackathon

* **Nexus usage:** Nexus Auto routes the swarm, the equivalence check, the rework writer and the Claude Code builder used in the live demo.
* **Ultra-fast is load bearing:** multiple swarm generations inside one agent turn only works when each call returns almost instantly. A live comparison with a standard deployment has not been measured.
* **Customers could use it tomorrow (Indie track, Nexus Auto category):** one install, works with the agent a team already uses, exit code based so it drops into any pipeline.

## Prior art and how we differ

| Existing | Gap Andon fills |
|---|---|
| Test gate hooks for coding agents | They prove tests pass, not that tests can catch bugs |
| Mutation testing hooks (mutmut, PIT, Stryker in an agent loop) | Rule based syntactic mutants, slow, noisy |
| Meta ACH (LLM generated mutants) | Internal batch tool, not inside an agent turn |
| Company agent swarms (for example Kimi Agent Swarm) | Swarms used to split work for speed, not adversarial search |

Andon combines intent aware LLM mutants, swarm intelligence (stigmergy plus evolution) and live gating inside the agent's turn.

## Pitch lines

* "Software factories turned off the lights. Andon is the inspection that works in the dark."
* Technical judges: "A coding agent builds, a swarm of Ultra-fast open models attacks, and real tests decide. The swarm finds weak tests on its own through a shared scent board, and breeds the bugs that survive."
* Business judges: "Your agents can ship without you reading every diff, with a receipt proving the tests would have caught a bad change."

## Success metrics shown in the demo

* **Yield:** share of changes that pass inspection on the first try
* **Defects caught:** mutants killed by the suite
* **Escape rate:** mutants that survived before rework
* **Inspection time and cost per change**
* **Open model share:** portion of model calls served by open models (from Nexus and our own usage counters)
