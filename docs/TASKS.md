# Tasks

Owners are defaults; reassign by editing this file. Agents pick the lowest numbered open task they own whose dependencies are done. Tick boxes as criteria pass and add a dated one line note.

Owner key: `claude` (Claude Code via Nexus), `codex` (Codex via Nexus), `opencode` (OpenCode via Nexus), `antigravity`, `human`.

Schedule (US Eastern): build Tue Dec 15 and Wed Dec 16, **rest day Thu Dec 17**, showcase Fri Dec 18 at 12:00 PM ET, polish Sat and Sun, **submit before Sun Dec 20 11:59 PM ET** (updated deadline).

---

## Phase 0: prove the risky part (Tue Dec 15)

### T0 Human setup (`human`)
- [x] Repo created, these docs committed
- [ ] Nexus installed, each agent tool signed in through Nexus
- [ ] Fireworks API key in `.env`, first Ultra-fast daily challenge submitted
- [ ] Register on HackerSquad with the Nexus email

### T1 Project skeleton (`opencode`)
Files: `pyproject.toml`, `andon/__init__.py`, `andon/config.py`, `andon/cli.py` (stubs), `.env.example` check, `.gitignore`, `ruff` config, `tests/test_smoke.py`
- [x] `uv sync` and `uv run andon --help` work
- [x] `config.py` loads every variable in `.env.example` with defaults from `SWARM.md`
Depends on: nothing

### T2 Fireworks client (`claude`)
Files: `andon/llm.py`, `tests/test_llm.py`
- [x] async JSON completion with pydantic validation, semaphore, retry, per call deadline
- [x] usage, latency and cost accumulated per run
- [x] tests mock HTTP in-process with `httpx.MockTransport`
Depends on: T1

### T3 Spike: one mutant end to end (`claude`)
Files: `scripts/spike.py` (throwaway)
- [ ] one attacker call against `demo/checkout/checkout/refunds.py`, apply, run one test, print killed or survived and total ms
- [ ] **under 10 seconds** wall time. Record the number in the notes. If it fails, stop and rethink before Phase 1.
Depends on: T2, T4 (minimal)

### T4 Demo target service (`opencode`)
Files: `demo/checkout/**`
- [x] service and weak tests exactly as in `DEMO.md`, suite under 2 s, all green
- [x] base commit tagged `demo-base`
Depends on: T1

## Phase 1: engine (Wed Dec 16)

### T5 Diff, coverage map, sandbox (`codex`)
Files: `andon/diff.py`, `andon/coverage_map.py`, `andon/sandbox.py`, tests
- [x] changed hunks from `git diff base` including untracked files
- [x] line to tests map via `pytest --cov --cov-context=test`, cached by runnable snapshot and diff
- [x] sandbox copy, patch and selected tests in bounded concurrent subprocesses, timeout handling and baseline check
Depends on: T1, T4

### T6 Swarm engine and gate (`claude`)
Files: `andon/swarm/**`, `andon/gate.py`, tests
- [ ] attacker, judge (validity, dedup, equivalence), scent board, specialists, breeder exactly per `SWARM.md`
- [x] gate verdicts and exit codes per `ARCHITECTURE.md`, rework round state in `.andon/state.json`
- [x] Stop hook sample provided for manual use per overnight scope
- [x] unit tests for scent math and specialist weights with fixed seeds
Depends on: T2, T5

### T7 Events, receipts, server (`codex`)
Files: `andon/events.py`, `andon/receipt.py`, `andon/server.py`, `andon replay`, tests
- [x] JSONL writer and SSE fan out, `GET /runs`, `GET /runs/{id}`
- [x] receipt md + json with all metrics
- [x] `andon replay` streams a fixture with timing
Depends on: T1 (can start against the schema before T6 is done)

### T8 Dashboard from fixtures (`antigravity`)
Files: `dashboard/**`, `fixtures/events/demo_run.jsonl` (hand written first version)
- [x] layout and key moments per `DASHBOARD.md`, driven by replay
- [ ] screenshot attached in notes
Depends on: T7 replay (can mock SSE until then)

## Rest day (Thu Dec 17)

Nothing scheduled. Only fix a blocker if one exists.

## Phase 2: full loop (Fri Dec 18)

### T9 Full loop on the demo (`claude`)
- [ ] live task "add partial refunds" run by Claude Code via Nexus, Stop hook triggers Andon, cord pulls, builder writes tests, re-inspection passes
- [ ] 3 generations x 40 attacks under 20 s with Ultra-fast; record real numbers
- [ ] real event log saved to `fixtures/events/demo_run.jsonl`
Depends on: T6, T7

### T10 Showcase prep (`human`)
- [ ] 60 second live version of the demo ready for the 12:00 PM ET midweek showcase

## Phase 3: polish (Sat Dec 19 to Sun Dec 20)

### T11 Compare mode and metrics (`antigravity` UI, `codex` backend)
- [ ] `--no-ultra` run recorded, `?compare=1` shows both
- [x] yield, escape rate, cost, open model share on the receipt card

### T12 Stretch: defender swarm (`claude`)
Only if T9 is solid by Saturday noon. Per `SWARM.md`.

### T13 Submission (`human`)
- [ ] video recorded per `DEMO.md`, backup take saved
- [ ] Nexus dashboard screenshot included
- [ ] README final, repo public, HackerSquad submission done before Sun Dec 20 11:59 PM ET

---

## Requests

Agents: add cross task requests here as `- [ ] (from Tn to Tm) what you need`.

## Overnight assignments

2026-12-15. Integrated the reviewed-catalog mock loop, captured runtime recordings
for stopped, shipped and mock comparison runs, and verified generated events in
the dashboard reducer. The live Fireworks and Nexus checks require configured
accounts. The live model client currently ranks reviewed candidates and handles
judgment and rework. Open-ended source generation is outside the verified path.


- [x] Foundation and shared interfaces, owned by the manager.
- [x] T5 and T7 execution and event infrastructure, owned by the isolated Codex worker.
- [x] T8 and T11 dashboard, owned by the isolated Antigravity worker.
- [x] T4 fixture and demonstration service, owned by the isolated OpenCode worker.
- [x] Fireworks transport and reviewed-catalog swarm and gate, implemented and mock-tested by the manager.
- [x] Integration and generated mock recordings, owned by the manager.
- [x] Independent review and final handoff, owned by the manager.


2026-12-15. Both independent reviews completed. Scope regressions and the full
mock loop passed on the re-reviewed integration snapshot.

## Overnight phase 2

- [x] Implement and mock-test live intent-aware generation and survivor breeding.
- [x] Implement and mock-test the rootless Docker executor and snapshot checks.
- [x] Classify mixed deletions and replacements and verify regression behavior.
- [x] Profile reviewed local execution at 1, 10, 20 and 40 mutations per generation.
- [x] Verify interruption, incomplete run handling, rework and replay.
- [x] Review the exact final application commit and complete the handoff.
- [ ] Verify real rootless Docker and Fireworks on the configured host.
- [ ] Collect real Ultra-fast and standard comparison measurements.

## Live activation

- [x] Audit the reviewed checkpoint, effective settings, provider readiness, and host capacity.
- [ ] Provision or identify an authorized rootless execution host and verify isolation locally.
- [ ] Configure Fireworks deployments and verify Nexus builder routing.
- [ ] Authorize and verify the first live mutation, then scale with separate approval.
- [ ] Approve and demonstrate the Claude Code hook and compare verified deployments.

## Reviewed-demo Fireworks activation

- [x] Add structural AST checks and an opt-in local live backend for the built-in checkout snapshots.
- [x] Verify the Fireworks path with mocked responses and actual selected fixture tests.
- [x] Independently review the integration and document the activation command.

## Numbered-site live validation

- [x] Record sanitized response, site and AST diagnostics and validate offline.
- [x] Run one authorized ten-attempt Nexus Auto generation and record its evidence.
- [x] Preserve the successful live builder trial and offline reinspection receipt.
- [ ] Reach at least eight validated proposals in ten in an authorized run.

2026-12-18. Seven passed and three truncated. Stopped at the authorized run.

## Generation reasoning efficiency

- [x] Verify documented effort controls and record provider acceptance of the low generation setting.
- [x] Reach at least eight of ten validated proposals in one authorized run.
- [x] Preserve stricter judge tuning, strict rework validation and deterministic fallback.
- [x] Preserve both live comparison runs and the earlier builder evidence.

2026-12-18. Ten of ten passed at low effort, with eight unique mutations and zero truncations.

## Low-effort repeatability and multi-generation validation

- [x] Verify repeatability and live structured rework with the bounded ten-attempt run.
- [x] Record live multi-generation scent, specialist choices, lineage and deduplication.
- [x] Preserve replay recordings, receipts and per-request Nexus usage.
- [x] Complete the isolated review of the exact integration checkpoint.
- [x] Ground rework suggestions in the patched behavior.
- [x] Display scheduled parents and detailed rejections in dashboard replay.
- [ ] Verify a two-parent live child through equivalence and covering tests in any separately authorized future work.

2026-12-18. The bounded runs used 18 and 41 requests. The two-parent live
child passed AST validation and the equivalence response truncated.

## Release preparation

- [x] Close the rework grounding and replay lineage findings.
- [x] Verify the release and review the exact application commit.
- [x] Prepare the README, demo script and submission kit.
- [ ] Complete the human steps in `SUBMISSION.md`.

2026-12-18. Frozen at `dc47d95` with two documented low-impact limitations.
