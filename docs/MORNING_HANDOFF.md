# Andon morning handoff

## Executive summary

The local integration branch is `andon/overnight`. It contains a Python
inspection CLI, reviewed-fixture execution, an adaptive swarm, a Claude Code
Stop-hook example, JSONL receipts and events, a FastAPI event server, and a
React dashboard. The checkout demonstration and its generated recordings are
the current integration checkpoint. No remote changes or paid inference
requests were made.

## Application readiness

| Subsystem | State | Verification and scope |
| --- | --- | --- |
| Foundation | Verified | Locked uv project, configuration, shared Pydantic schemas and CLI contracts |
| Fireworks client | Mock-tested | HTTP/2 client, JSON validation, timeout and retry, usage fields and explicit live settings |
| Diff and coverage | Verified | Scoped Git changes, exact pytest node IDs, snapshot-keyed baseline cache and uncovered lines |
| Sandbox | Verified for reviewed fixtures | Separate workspaces, bounded subprocesses, limited environment and digest-based fixture admission |
| Swarm | Mock-tested | Seeded scent and specialist adaptation, catalog-based candidates, deduplication and survivor lineage |
| Gate | Verified in focused tests | Red baseline remains unverified, exit-code mapping and Claude fail-open behavior |
| Events and receipts | Verified | JSONL persistence, sequence IDs, replay and Markdown plus JSON output |
| Backend API | Verified | History, details and SSE including reconnect |
| Dashboard | Verified in frontend tests | Production build, event reducer, history, fixture player, comparison and replay labels |
| Demo | Integration pending | Checkout package, snapshot pins and real mock-run recordings |
| Testing | In progress | Integrated focused regression and static analysis passed. End-to-end mock regression pending |
| Documentation | In progress | Workflow and configuration are documented. Final checks and review evidence pending |

## How to run

Install the dependencies from the repository root.

```bash
uv sync --locked
npm --prefix dashboard ci
```

Start the API and dashboard using two terminals.

```bash
uv run andon serve
npm --prefix dashboard run dev
```

Run the mock demo once or start both local services with it.

```bash
uv run python scripts/mock_demo.py
uv run python scripts/mock_demo.py --serve
```

Replay recorded runs into the server's event directory.

```bash
uv run andon replay fixtures/events/mock-stopped.jsonl --speed 2
uv run andon replay fixtures/events/mock-shipped.jsonl --speed 2
```

Run the regression checks.

```bash
uv run pytest -q
uv run ruff check
npm --prefix dashboard run typecheck
npm --prefix dashboard test
npm --prefix dashboard run build
npm --prefix dashboard run format:check
npm --prefix dashboard audit --audit-level=moderate
```

## Human setup

- Set `ANDON_INFERENCE_MODE=live` and `FIREWORKS_API_KEY` locally when live
  testing is authorized. Keep credentials in the ignored `.env`.
- Set `FIREWORKS_SWARM_MODEL` and `FIREWORKS_JUDGE_MODEL` to the exact deployment
  IDs from your Fireworks account. Set `FIREWORKS_SLOW_MODEL` to the comparable
  non-Ultra deployment for `--no-ultra`. Actual IDs depend on enabled account
  deployments and were unavailable in this session.
- `FIREWORKS_BASE_URL` defaults to `https://api.fireworks.ai/inference/v1`.
  Optional `ANDON_PRICE_IN_PER_M` and `ANDON_PRICE_OUT_PER_M` take your
  deployment prices in USD per million tokens. Mock receipts have no live cost.
- Authenticate Claude Code and configure Fireworks Nexus, then launch your
  authorized builder through `nexus auto`. Confirm usage on the Nexus dashboard.
- Enable the project Stop hook manually from `examples/claude-stop-hook.json`
  when you are ready to use it.

## Verification and limits

The manager ran 29 focused Python tests, Ruff, 11 dashboard tests, the TypeScript
check, the production build and formatting checks. The npm audit was clean
after the Vitest update. The local HTTP smoke replayed both dashboard fixtures
and validated run history, detail and SSE. It used bundled dashboard data.

The host denies unprivileged namespaces and has no bubblewrap. The fallback
executes only a reviewed fixture tree whose complete runnable content matches
an approved SHA-256 digest. The live Fireworks path can rank reviewed
business-logic candidates, judge equivalence and write rework text. The mock
demo uses the same local test infrastructure. Real Fireworks requests, Nexus
telemetry and Ultra-fast speed targets have not been measured.

## Git and workers

- Foundation `e071ac2d43385451847715396c45fbaeb6d9565c`.
- Dashboard Antigravity `gemini-4-carbon`. Branch
  `t3/build-factory-floor-dashboard` at `708769b9a0affc86145c958118d92d866dfeb1c6`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A2c99bb6d-3f19-474e-8188-581a2c14743d%3Adelegate-task%3Ac78e45ff-880c-4047-aa7c-d14d5046f0b6>
- Execution Codex `gpt-6.2-sol`. Branch `t3/implement-worker-interfaces-e071ac2`
  at `56951962e25820fbc04b36e69416f255dab68880`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A2c99bb6d-3f19-474e-8188-581a2c14743d%3Adelegate-task%3A44f73c91-8901-4a85-a079-51c6bbd9027a>

## Remaining priorities

1. Integrate reviewed checkout fixtures and verify the stop, rework and ship sequence.
2. Record actual mock outputs and review the exact integrated commit in an isolated checkout.
3. Configure Fireworks and verify the live model path with your authorized deployments.
4. Configure Nexus and connect the Claude Code project Stop hook.
5. Measure real Ultra-fast latency and cost, then rehearse the showcase against the recordings.
