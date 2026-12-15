# Architecture

## Repo layout

```
andon/
  cli.py              typer app: run, gate, serve, replay
  config.py           settings from env (.env), pydantic BaseSettings
  events.py           event bus: append JSONL + fan out to SSE subscribers
  llm.py              async Fireworks client, JSON mode, usage and cost tracking
  diff.py             parse `git diff` into changed hunks per file
  coverage_map.py     map changed lines to covering tests (pytest-cov contexts)
  sandbox.py          isolated workspace copies, apply mutant, run selected tests
  swarm/
    models.py         Mutant, Attack, Generation, ScentBoard pydantic models
    attacker.py       one attacker call -> candidate mutant
    judge.py          validity checks + equivalent mutant filter
    scent.py          pheromone board over changed lines
    specialists.py    attack style population weights
    breeder.py        crossover and escalation of survivors
    engine.py         generation loop that ties it together
  gate.py             andon cord: verdict, rework orders, escalation
  receipt.py          markdown + JSON receipt
  server.py           FastAPI: SSE stream, run history, metrics
dashboard/            Vite React TS factory floor
demo/checkout/        demo target service with deliberately weak tests
fixtures/events/      recorded event logs for dashboard dev and backup demo
tests/                our own tests, all model calls mocked
.andon/               runtime output (gitignored): events, receipts, sandboxes
```

## Data flow for one inspection

```
andon run / andon gate
  │
  ├─ diff.py           changed hunks (file, start, end, text)
  ├─ coverage_map.py   line -> [test node ids]   (cached per commit)
  ├─ engine.py
  │    for gen in 1..G:
  │       pick lines by scent, styles by specialist weights
  │       attacker.py  xN in parallel  ──▶ Fireworks (Ultra-fast)
  │       judge.py     drop invalid + equivalent  ──▶ Fireworks
  │       sandbox.py   apply + run covering tests, in parallel
  │       scent.py     deposit on survivors, evaporate
  │       specialists.py  reweight styles
  │       breeder.py   seed next gen from survivors
  ├─ gate.py           verdict: PASS | CORD (survivors) | ESCALATE
  └─ receipt.py        .andon/receipts/<run_id>.{md,json}
every step emits events -> .andon/events/<run_id>.jsonl -> SSE -> dashboard
```

## CLI contract (frozen)

| Command | Behaviour | Exit code |
|---|---|---|
| `andon run --repo PATH --base REF [--task TEXT] [--no-ultra]` | Full inspection, prints summary | 0 pass, 1 cord, 3 escalate, 4 error |
| `andon gate [--hook claude]` | Same as run on the working tree vs `HEAD`, reads task text from `.andon/task.md` if present, tracks rework round in `.andon/state.json` | 0 pass; with `--hook claude` returns 2 on cord so Claude Code keeps working |
| `andon serve [--port 8787]` | Event server and API | n/a |
| `andon replay FILE [--speed X]` | Replays a JSONL event log into the server | n/a |

## Shared schemas (frozen; change only via DECISIONS.md)

### Mutant

```json
{
  "id": "m_7f3a",
  "generation": 2,
  "parent_ids": ["m_12aa"],
  "style": "boundary",
  "file": "checkout/refunds.py",
  "line_start": 41,
  "line_end": 43,
  "original": "    if amount > order.total:\n",
  "replacement": "    if amount > order.total + 1:\n",
  "rationale": "Allows a refund one cent above the order total",
  "status": "proposed | invalid | equivalent | killed | survived | error",
  "killed_by": ["tests/test_refunds.py::test_full_refund"],
  "latency_ms": 412
}
```

`original` must match the file exactly and lie inside a changed hunk. `replacement` must parse (`ast.parse` for Python).

### Event envelope

```json
{ "ts": "2026-12-18T17:02:11.204Z", "run_id": "r_0012", "seq": 57, "type": "mutant.survived", "data": { } }
```

Event types and their `data`:

| type | data |
|---|---|
| `run.started` | `repo`, `base`, `task`, `ultra` (bool), `changed_lines` |
| `ticket.stage` | `ticket_id`, `stage`: `intake`, `assembly`, `inspection`, `rework`, `shipped`, `escalated` |
| `gen.started` | `generation`, `population`, `target_lines` |
| `mutant.proposed` | full Mutant |
| `mutant.rejected` | `id`, `reason`: `invalid` or `equivalent` |
| `mutant.killed` | `id`, `killed_by`, `test_ms` |
| `mutant.survived` | `id`, `test_ms` |
| `scent.updated` | `lines`: map of `"file:line"` to pheromone float |
| `specialists.updated` | `weights`: map of style to float |
| `gen.finished` | `generation`, `killed`, `survived`, `rejected`, `wall_ms` |
| `cord.pulled` | `survivor_ids`, `round` |
| `rework.sent` | `orders`: list of plain language rework orders |
| `run.finished` | `verdict`, `metrics` (see below) |
| `receipt.ready` | `path_md`, `path_json` |

`metrics`: `attacks`, `valid`, `killed`, `survived`, `rejected`, `wall_ms`, `model_calls`, `prompt_tokens`, `completion_tokens`, `cost_usd`, `open_model_share`.

## Concurrency and speed budget

* Attacker and judge calls: `asyncio` with a semaphore (`ANDON_MAX_INFLIGHT`, default 32).
* Test runs: process pool sized to CPU count, each in its own sandbox copy.
* Sandboxes: copy only the target package and tests into `.andon/sandbox/<mutant_id>/` (use hardlinks or `shutil.copytree` with ignore patterns; never copy `.git`, `.venv`, `node_modules`).
* Target on the demo repo: 3 generations x 40 attacks under 20 seconds wall time with Ultra-fast.
* Coverage map is computed once per base commit and cached in `.andon/cache/`.

## Failure behaviour

* A model call that times out or returns bad JSON is dropped and logged as `mutant.rejected` with reason `invalid`. One bad call never fails the run.
* If the test suite fails on the unmutated code, Andon stops with exit 4 and a clear message: inspection only runs on a green baseline.
* If more than half of a generation errors, abort with exit 4 rather than report a misleading pass.
