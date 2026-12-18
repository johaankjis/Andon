# Andon

**An intelligent mutation-testing quality gate for autonomous coding agents.**

A coding agent says the work is done and the tests are green. Andon asks whether
those tests would notice if the code were wrong. A swarm of fast open models slips
small, plausible bugs into the changed lines, and the real test suite runs against
each one. If a bug survives, Andon stops the line and tells the builder which
behavior is untested.

![A live inspection stopped by a surviving refund bug](docs/images/single-mutation.png)

*Replay of live run `r_4b9514fa96cc472b`. A model changed `>` to `>=` in a refund
check, every covering test still passed, and Andon pulled the cord in 3.7 seconds.*

Built for the Fireworks Ultra-fast Buildathon, December 2026. Requested registration:
Startup track, Open + closed model selection, subject to organizer approval.

## The problem

Agents write code faster than people can review it, and a green suite only shows
that the tests passed. Agents often write tests that run the code without checking
much. Mutation testing exposes this, but classic tools are slow and generate many
changes nobody cares about, so they rarely run inside an agent's loop.

## How it works

```mermaid
flowchart LR
    A[Agent's diff] --> B[Map changed lines<br/>to covering tests]
    B --> C[Swarm proposes edits<br/>Fireworks via Nexus Auto]
    C --> D[AST validation<br/>and deduplication]
    D --> E[Equivalence check<br/>Fireworks]
    E --> F[Run covering tests<br/>in a disposable copy]
    F -->|caught| G[Receipt]
    F -->|survived| H[Pull the cord]
    H --> I[Rework order<br/>to the builder]
    I --> A
    F -.->|scent, style weights,<br/>parents| C
```

The models only propose. Whether a bug was caught is decided by running pytest.

**Shared scent (stigmergy).** Surviving bugs leave scent on their lines, and scent
fades each generation. Later attacks favor lines with more scent, so the swarm
concentrates on weak tests without central direction.

**Adaptive specialists.** Attacks come in seven styles, such as boundary,
arithmetic and state. Styles whose bugs survive are drawn more often next time.

**Evolutionary crossover.** Survivors become parents. The next generation varies
one survivor or combines two from the same function.

**Structured AST edits.** Models never write code into the repository. They pick
from numbered sites and an allowed list of operators and integers. Andon renders
the edit, then compares the full syntax tree to confirm that only one or two
approved positions changed.

**Grounded rework orders.** Orders are built from the validated edit, the original
code and the tests that missed it. The model's own explanation is not used,
because a recorded run showed it can be wrong. When a limit check changes, Andon
works out the correct behavior from the code and skips the model. Otherwise a model
suggests a test, which is added after the verified facts.

![Ancestry and rejection reasons from a three-generation live run](docs/images/ancestry.png)

*Live run `r_310856fa789b4f47`. Solid amber survived, green was caught, dashed blue
was a duplicate and red was cut off by the model's output limit.*

## Fireworks and Nexus

- The swarm, the equivalence check and the rework writer call Fireworks Chat
  Completions with model `auto` and Fireworks-only Nexus routing.
- Most requests were served by `deepseek-v4p1-flash-1214-ultrafast`. Receipts
  record the served model, latency, finish reason and tokens for every request.
- Generation uses JSON Schema output and can request low reasoning effort.
- The rework builder was Claude Code connected to Nexus Auto.

## Results

Every row links to its receipt. **Live** rows used real Fireworks inference and
ran the demo's real tests.

| Live run | Attempts | Passed validation | Reached tests | Caught / survived | Requests | Time | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [Single mutation](fixtures/receipts/r_4b9514fa96cc472b.json) | 1 | 1 | 1 | 0 / 1 | 3 | 3.72 s | Cord |
| [Ten, default effort](fixtures/receipts/r_4adf598175ac4442.json) | 10 | 7 | 5 | 2 / 3 | 16 | 12.24 s | Cord, incomplete |
| [Ten, low effort](fixtures/receipts/r_256dcd519c76447d.json) | 10 | 10 | 8 | 4 / 4 | 19 | 5.78 s | Cord |
| [Ten, low effort, repeat](fixtures/receipts/r_76d510eaaef64b84.json) | 10 | 10 | 7 | 3 / 4 | 18 | 5.50 s | Cord |
| [Three generations of ten](fixtures/receipts/r_310856fa789b4f47.json) | 30 | 28 | 9 | 3 / 6 | 41 | 11.78 s | Cord, incomplete |

After the builder added tests, the [reinspection](fixtures/receipts/r_d4bf323bbb934fad.json)
caught the single mutation's bug in 0.72 s with no model calls.

Two earlier live runs ended unverified and are kept too:
[a first attempt](fixtures/receipts/r_a954ba0cf88f489c.json) cut off by its output
limit, and [a ten-attempt run](fixtures/receipts/r_37cccb626e4648b7.json) where nine
responses failed validation. They led to the numbered-site design.

**Fixture benchmark, no inference:** 120 test executions over three waves of 40 took
9.58 s with four workers ([data](fixtures/benchmarks/local-fixture-benchmark.json)).
This measures local test execution only.

What these numbers do not show:

- The two effort settings were compared once each and were routed to different
  mixes of models, so the speedup cannot be credited to effort alone.
- There is no live comparison of Ultra-fast against a standard deployment. The
  dashboard's comparison recording uses mock inference.
- Fireworks returned no billing amount, so no cost is claimed.

## Try it without an account

You need Linux, Python 3.11+, [uv](https://docs.astral.sh/uv/), Git and Node 22.12+
or 24.

```bash
uv sync --locked
npm --prefix dashboard ci
uv run python scripts/mock_demo.py --serve
```

Open <http://127.0.0.1:5173>. The mock demo uses a fixed catalog of bugs and real
pytest runs: it stops on weak tests, adds better ones, then passes.

To watch the recorded live runs, leave that running and use a second terminal:

```bash
uv run andon replay fixtures/events/live-nexus-single-mutation.jsonl
uv run andon replay fixtures/events/live-builder-reinspection.jsonl
uv run andon replay fixtures/events/live-nexus-low-three-by-ten.jsonl --speed 2
```

## Run it live

This spends Fireworks credit. Put these in `.env`, which Git ignores:

```dotenv
FIREWORKS_API_KEY=<your key>
FIREWORKS_SWARM_MODEL=auto
FIREWORKS_JUDGE_MODEL=auto
FIREWORKS_SLOW_MODEL=auto
FIREWORKS_NEXUS_ONLY=true
FIREWORKS_MAX_RETRIES=0
FIREWORKS_REQUEST_LIMIT=21
FIREWORKS_GENERATION_REASONING_EFFORT=low
```

Then run one mutation, which makes at most three requests:

```bash
ANDON_INFERENCE_MODE=live ANDON_SANDBOX_BACKEND=reviewed-demo \
  ANDON_GENERATIONS=1 ANDON_POPULATION=1 ANDON_GEN_DEADLINE_MS=20000 \
  uv run python scripts/live_smoke.py --allow-live --no-ultra
```

Exit code 0 means the bug was caught, 1 means it survived and 4 means the run could
not be verified. Larger runs are described in
[docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

To gate a Claude Code session, copy the entry from
[examples/claude-stop-hook.json](examples/claude-stop-hook.json) into your project's
hook settings. Other agents can run `uv run andon gate` as their last step.

## Testing and review

```bash
uv run pytest -q
uv run pytest -q demo/checkout/tests demo/checkout/rework/rework_refund_boundaries.py
uv run ruff check && uv run ruff format --check
npm --prefix dashboard run typecheck
npm --prefix dashboard test
npm --prefix dashboard run build
```

At application commit `dc47d95`, 112 backend, 22 checkout and 23 dashboard tests
passed, along with linting, formatting, type checking and the production build.
Tests never call a real model. Two independent
reviews, by a separate AI agent working offline, covered the release. The first found
five issues. The second reviewed `dc47d95` itself, reran every check and confirmed
four closed. It kept one rare case open and found one minor issue, both listed below.

## Security boundaries

- Models can change only existing operators, integers and booleans in changed,
  test-covered business logic. They cannot add calls, imports or statements.
- The `reviewed-demo` runner accepts only the bundled checkout, matched by SHA-256.
  It is a resource-limited subprocess, **not a sandbox**.
- Other projects need the rootless Docker backend, which has no network and a
  read-only copy of the code. It has been tested with mocks only, never against a
  real Docker daemon.
- Credentials stay in `.env`. Receipts leave out prompts, raw responses and keys.

## Known limitations

- Python and pytest only. Live inspection has run only on the bundled checkout.
- In the live demo the builder was told to copy a prepared test file. That shows the
  stop, rework and reinspect loop. It does not show a model writing the tests.
- The builder and the swarm were served by the same model in that demo.
- The Stop hook is covered by automated tests and has not gated a live session.
- All three live crossovers were cut off by the output limit before reaching the
  tests. Crossover is shown end to end only in mock runs.
- Duplicates are common: 18 of 30 attempts in the three-generation run.
- When a model suggests the test, the suggestion can still be vague or wrong. The
  verified facts come first in the order.
- Derived orders assume ordinary comparisons. With Python's optional `FloatOperation`
  trap enabled, comparing a `Decimal` to a float raises an error that the order does
  not mention.
- An order Andon derives itself still counts toward `ANDON_LIVE_REWORK_REQUEST_LIMIT`,
  so a limited run can make fewer rework requests than allowed, never more.
- The recorded live runs predate the current rework orders, which have been tested
  with mocked models only.

## License

[MIT](LICENSE). Copyright 2026 Johaan Kathilankal Jis.

## More

[Architecture](docs/ARCHITECTURE.md) · [Swarm algorithm](docs/SWARM.md) ·
[Submission kit](docs/SUBMISSION.md) · [Demo script](docs/DEMO.md) ·
[Decisions](docs/DECISIONS.md) · [Full run history](docs/MORNING_HANDOFF.md)
