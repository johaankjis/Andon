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
  models.py           shared pydantic schemas: Mutant, Metrics, InspectionResult
  swarm/
    engine.py         mock generation loop, live dispatch, rework grouping
    live.py           live generation, judging, breeding and rework orders
    edits.py          numbered sites, edit rendering, AST validation
    catalog.py        reviewed mutations for mock runs
    scent.py          pheromone board over changed lines
    specialists.py    attack style population weights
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
  │       live.py      N proposals in parallel  ──▶ Fireworks
  │       edits.py     validate the AST; live.py drops duplicates
  │       live.py      equivalence check  ──▶ Fireworks
  │       sandbox.py   apply + run covering tests, in parallel
  │       scent.py     deposit on survivors, evaporate
  │       specialists.py  reweight styles
  │       live.py      seed next gen from survivors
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

## Local verification modes

`ANDON_INFERENCE_MODE=mock` uses reviewed checkout mutations. Fixtures have
stable keys for seedable selection and optional parent keys for escalation or
crossover. The mock receipt carries local wall times and leaves model tokens,
model cost, and open model share unset. `ANDON_MOCK_LATENCY_MS` adds simulated
inference latency, recorded separately from test execution.

Live mode proposes typed edits inside covered, changed business-rule functions.
The model selects exact existing tokens and supplies changed numeric values or
operators within a bounded grammar. Andon renders the edit, validates the patched
AST and scope, then deduplicates the patched source and asks the equivalence judge.
Later waves use survivor scent, specialist weights, one-parent variation and
two-parent crossover. Live execution can use a local rootless Docker backend
or the reviewed-demo backend. Docker readiness pins the image for the run. The
reviewed-demo backend accepts only the built-in checkout digests and independently
validates the rendered AST edits before it runs the pinned tests in a disposable
copy. Mutant snapshots must match the baseline digest on either backend.

The `run.started` payload carries `inference_mode` and optional `hunks` for
the dashboard code view. A `run.finished` verdict can be `unverified` and
include uncovered lines and an explanation. The CLI emits a receipt and returns
exit 4 for an unverified explicit run. Claude Code hook mode emits the diagnostic
and returns 0 for infrastructure errors.

Local runs keep event and receipt data in `.andon` by default. Set
`ANDON_DATA_DIR` to the same location for the CLI and server.

The gate retains the previous stopped run for the same task and commit.
A subsequent inspection re-evaluates matching survivors from its receipt,
including offspring whose parents are now killed. Set `ANDON_RECHECK_RECEIPT`
to request the same behavior for a standalone run. Rechecks must match the
reviewed catalog and current changed scope.

The configured population is a per-generation limit. `gen.started.population`
reports scheduled candidates, with `population_limit` reporting the configured
limit. Finite fixture catalogs can schedule fewer than 40 candidates per wave.
Receipt paths in events are relative to the event store's data directory.
