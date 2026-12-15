# Andon

Andon checks how well pytest detects plausible regressions in a Python change.
It maps changed lines to covering tests, evaluates isolated mutations, and explains
which behaviors need stronger assertions. Survivors change the targeting and
specialist mix of later generations. A clean inspection describes what the tests
caught in that run.

## Run locally

```bash
uv sync
npm --prefix dashboard ci
uv run python scripts/mock_demo.py --serve
```

Open the URL printed by Vite. The demo runs a green but incomplete payments suite,
reports the missed refund boundaries, applies additional tests in a disposable Git
checkout, and inspects the change again. The dashboard labels simulated inference.
The receipts report local execution measurements.

## Commands

```bash
uv run andon run --repo demo/checkout --base demo-base
uv run andon gate
uv run andon replay fixtures/events/mock-stopped.jsonl --speed 2
uv run andon replay fixtures/events/mock-shipped.jsonl --speed 2
uv run andon replay fixtures/events/mock-comparison.jsonl --speed 2
uv run pytest
uv run ruff check
```

Open the dashboard with `?compare=1` after replaying the shipped and comparison
recordings. These are measured local fixture runs in mock inference mode.

The Stop hook example is in [examples/claude-stop-hook.json](examples/claude-stop-hook.json).
Place the entry in your project hook settings when you are ready to enable it.

## Configuration

Mock inference is the default. Copy `.env.example` to `.env` only when you need
overrides. Live requests require explicit live mode, a Fireworks key, and model
IDs from your account. See [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) for the
Fireworks and Nexus setup and [docs/DECISIONS.md](docs/DECISIONS.md) for the
reviewed fixture execution boundary.

The event, mutation, and command contracts are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Current verification and known gaps
are tracked in [docs/STATUS.md](docs/STATUS.md).

Built for the Fireworks Ultra-fast Buildathon, December 2026.
