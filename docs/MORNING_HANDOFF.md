# Andon morning handoff

## Executive summary

The local integration branch is `andon/overnight`. It contains a Python
inspection CLI, reviewed-fixture execution, an adaptive swarm, a Claude Code
Stop-hook example, JSONL receipts and events, a FastAPI event server, and a
React dashboard. The checkout demonstration and its generated recordings are
verified through the stop, test-only rework, and passing reinspection. The
weak tests missed seven of eleven evaluated mutations. The revised suite killed
all seven on reinspection, including both the one-parent and two-parent variants.
No remote changes or paid inference requests were made.

## Application readiness

| Subsystem | State | Verification and scope |
| --- | --- | --- |
| Foundation | Verified | Locked uv project, configuration, shared Pydantic schemas and CLI contracts |
| Fireworks client | Mock-tested | HTTP/2 client, JSON validation, timeout and retry, usage fields and explicit live settings |
| Diff and coverage | Verified | Scoped Git changes, exact pytest node IDs, snapshot-keyed baseline cache and uncovered lines |
| Sandbox | Verified for reviewed fixtures | Separate workspaces, bounded subprocesses, limited environment and digest-based fixture admission |
| Swarm | Mock-tested | Seeded scent and specialist adaptation, catalog-based candidates, deduplication and survivor lineage |
| Gate | Verified locally | Red baseline, cord exit 2, round persistence, escalation and automatic retesting of matching survivors |
| Events and receipts | Verified | JSONL persistence, sequence IDs, replay and Markdown plus JSON output |
| Backend API | Verified | History, details and SSE including reconnect |
| Dashboard | Verified in frontend tests | Production build, history, playback, comparison and replay labels. The reducer consumes the actual CLI recordings |
| Demo | Verified | Reviewed digests for weak and reworked checkout, baseline tag, three actual mock recordings |
| Testing | Verified | Python, checkout, frontend and end-to-end mock regressions pass |
| Documentation | Ready for local use | Startup, replay, settings, scope and workflow are documented |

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
uv run python scripts/mock_demo.py --serve --compare
```

Replay recorded runs into the server's event directory.

```bash
uv run andon replay fixtures/events/mock-stopped.jsonl --speed 2
uv run andon replay fixtures/events/mock-shipped.jsonl --speed 2
uv run andon replay fixtures/events/mock-comparison.jsonl --speed 2
```

Run the regression checks.

```bash
uv run pytest -q
uv run pytest -q demo/checkout/tests demo/checkout/rework/rework_refund_boundaries.py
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

The manager verified 31 Python tests, 22 checkout and rework tests, and 12
dashboard tests. TypeScript checking, the production build, Ruff, Prettier, and
npm audit passed. The direct CLI inspection against `demo-base` stopped with
seven survivors. The generated frontend test checks the same event envelopes
including crossover, rework, receipts and the comparison flag. The one-command
launcher served the dashboard on port 5173 and the API on port 8787. An HTTP
check received the three generated runs, their receipts and the SSE stream.

### Measured local mock runs

All three recordings used the deterministic checkout catalog and no Fireworks
requests. Times are measured on the local host. The no-Ultra example reused the
green reworked baseline coverage cache.

| Recording | Verdict | Evaluated | Killed | Survived | Wall time | First verdict |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `mock-stopped.jsonl` | Cord | 11 | 4 | 7 | 1.329 s | 0.714 s |
| `mock-shipped.jsonl` | Pass | 11 | 11 | 0 | 1.609 s | 0.799 s |
| `mock-comparison.jsonl` | Pass | 11 | 11 | 0 | 1.141 s | 0.320 s |

Peak observed test concurrency was four. On the stopped recording, diff
processing took 7.4 ms, baseline coverage took 438 ms, and generation
orchestration took 881 ms. Across concurrent mutant workers, snapshot copying
totaled 113 ms, Python process startup 17 ms, and selected pytest execution
2,918 ms. Validation totaled 7 ms and event writes 50 ms. Worker measurements
overlap. Test execution accounted for more local work than copying or startup.
The temporary workspaces reuse the installed environment.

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

- Checkout OpenCode `openrouter/recursive/flint-v1.1:free`. Branch
  `t3/checkout-cents-mutation-catalog` at `c2c8c0d289822690b8ea2f5f961f98c3a5e57758`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A2c99bb6d-3f19-474e-8188-581a2c14743d%3Adelegate-task%3Ae55cd774-632a-43ec-9212-52295ee305b8>
- Local baseline tag `demo-base` at `f10765a35c5cf1a1399d4732911aaedc18d83680`.
- Independent review requested on exact commit
  `6951aff7ec2b48fd2ed36306db18be9f8cdaaa30` in a fresh Codex worktree.
  Findings are pending.

## Morning priorities

1. Configure Fireworks and verify live requests with your authorized deployments.
2. Configure Nexus and connect the Claude Code project Stop hook.
3. Verify stronger execution isolation before inspecting checkout variants beyond the reviewed fixtures.
4. Measure live Ultra-fast latency, cost and open-model usage from actual provider data.
5. Rehearse the showcase and record the dashboard with live service data when available.
