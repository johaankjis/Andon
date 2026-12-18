# Overnight status

Phase 0 established on local branch `andon/overnight` from
`7b5b16d4f617d1dac7243099ac2471390f3837a0`. Initial tree was clean and contained
documentation only. `PROJECT_PROMPT.md` was absent. Python 3.11, uv, Node 24 and Git
are available. The host denies namespace creation and has no bubblewrap on PATH.

T3 advertises configured child-capable Codex, Antigravity and OpenCode instances.
Claude Code is unauthenticated. Nexus and live Fireworks are pending user setup.

Next checkpoint is parallel implementation from the shared foundation commit.

## Wave 1

Foundation commit `e071ac2d43385451847715396c45fbaeb6d9565c`.
T3 delegation requested with worktree isolation for Codex `gpt-6.2-sol`,
Antigravity `gemini-4-carbon`, and OpenCode `openrouter/recursive/flint-v1.1:free`.
Claude Code launch is blocked by authentication. The manager is implementing
inference transport, swarm coordination, gate orchestration, CLI, and demo integration.

### Checkpoint after the first T3 wait

- Manager integration branch: `andon/overnight` at `313c182` before this checkpoint.
- Antigravity is running on `t3/build-factory-floor-dashboard` from `e071ac2`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A2c99bb6d-3f19-474e-8188-581a2c14743d%3Adelegate-task%3Ac78e45ff-880c-4047-aa7c-d14d5046f0b6>
- T3 prepared the execution worktree on `t3/implement-worker-interfaces` at
  `313c182`, a descendant of the original foundation. The original worker
  instruction required exact `e071ac2`, so confirm its disposition before
  integrating. No OpenCode worktree was observed at this checkpoint.
- The manager committed the Fireworks HTTP interface, reviewed-catalog swarm,
  gate, CLI, demo runner and Stop hook sample. Initial verification was 11 Python
  tests and Ruff green. The cross-module mock demo regression is present and
  awaits execution infrastructure and demo fixtures.
- On resumption, inspect existing worktrees and the delegated results before
  assigning replacements. Integrate worker commits, adapt interfaces and fixture
  paths, run stop/rework/ship, record generated events and complete review.

### Dashboard integration

Antigravity completed the dashboard at `708769b9a0affc86145c958118d92d866dfeb1c6`.
Integrated as `f9bdf92`. The manager upgraded Vitest to clear npm advisories.
Type checking, 11 frontend tests, production build, formatting, and npm audit
passed. The browser transport awaits verification against generated backend events.

Codex execution worker moved its isolated checkout to the verified foundation
commit on `t3/implement-worker-interfaces-e071ac2`. Focused verification is in
progress. <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A2c99bb6d-3f19-474e-8188-581a2c14743d%3Adelegate-task%3A44f73c91-8901-4a85-a079-51c6bbd9027a>
T3 also created `t3/checkout-cents-mutation-catalog` for the OpenCode demo.

Next: integrate execution and demo commits, review the runnable checkout snapshots,
pin both exact SHA-256 digests, and run the integration test before recording logs.

### Execution integration

Codex completed on `t3/implement-worker-interfaces-e071ac2` at
`56951962e25820fbc04b36e69416f255dab68880`, following `d1bb29d`. The manager
integrated both commits as `56182bc` and `81c5429`. The active branch contains
the backend, dashboard and gate. The manager verified 29 Python tests and 11
frontend tests, including baseline failure, selected test outcomes, environment
sanitization, SSE reconnect, and explicit recording labels. The dedicated mock
demo test awaits the checkout worker. Exact fixture trust pins and recorded
runtime events remain to be added. No live Fireworks requests have run.

### Demo worker checkpoint

OpenCode `openrouter/recursive/flint-v1.1:free` is still running.
<t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A2c99bb6d-3f19-474e-8188-581a2c14743d%3Adelegate-task%3Ae55cd774-632a-43ec-9212-52295ee305b8>
The manager verified replay through the actual local HTTP server, history and SSE
using the bundled dashboard fixtures. The handoff is drafted. Next action is to
integrate the checkout commit and run the real mock scenario.

### Complete mock loop

Integrated OpenCode checkout `c2c8c0d289822690b8ea2f5f961f98c3a5e57758`
as `e58940d`. The local `demo-base` tag points to
`f10765a35c5cf1a1399d4732911aaedc18d83680`. The reviewed mock run stopped with
seven survivors and demonstrated survivor deposits, specialist adaptation, a
single-parent variant and a two-parent crossover. The reworked run killed all
eleven evaluated mutations, including all seven previous survivors.

The source review snapshot is `6951aff7ec2b48fd2ed36306db18be9f8cdaaa30`. Its
fresh T3 worktree checkout is `t3/review-andon-commit`. Review findings are pending.
The generated recordings are in `fixtures/events`; frontend integration tests
exercise the generated data. 31 Python tests, 22 demo tests and 12 frontend
tests passed alongside linting, type checking and the dashboard build. The
one-command launcher passed the local HTTP and SSE smoke check with three
generated runs and receipts.

### Independent review and fixes

The independent reviewer verified `6951aff7ec2b48fd2ed36306db18be9f8cdaaa30`.
It reproduced the demo's ignored `ANDON_DATA_DIR` setting and identified
static false-pass risks involving deleted Python code and changed statements
without an evaluated mutation. Fix `008e14b` added conservative scope checks,
receipt diagnostics, catalog coverage for the demo's error paths, and two
regression tests. New mock recordings are in `e1d3ca67b83428ed56e095cf899c33f4453b6848`,
the exact source and data snapshot sent to the second reviewer. The checkout
still stops on seven survivors. Reinspection kills all fourteen evaluated
mutations.

### Handoff complete

The second independent review verified exact clean HEAD
`e1d3ca67b83428ed56e095cf899c33f4453b6848` and passed nine focused regressions.
No P0 or P1 release blocker was confirmed. Mixed replacements that add at
least as many lines as they remove can still obscure individual deletions.
Final local checks passed 33 backend tests on Python 3.11 and 3.14, 22 demo
tests, 12 frontend tests, lint, formatting, type checking, the production build,
and npm audit. The final branch adds documentation to the reviewed source
snapshot. Remaining work and setup are in `MORNING_HANDOFF.md`.

## Phase 2 production readiness

Started from clean `4a72848ed193296fdf02e84bdab1e7146ab38b4d`.
The manager implemented structured live generation for bounded, ordinary
business-rule edits, prior survivor retesting, deadlines, equivalence, and
model-assisted escalation and crossover. The HTTP interface and mutation
scheduler are exercised with mocked Fireworks responses. An unavailable live
executor yields an unverified receipt before model traffic.

- Rootless sandbox worker, Codex `gpt-6.2-sol`, branch
  `t3/rootless-sandbox-executor`, started at `4a72848`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3Ab3fd77a3-d743-458b-8bed-be3113c74f08%3Adelegate-task%3Ae2adc102-d6c9-4ccf-b117-aa8442c28e01>
- Mixed diff worker, Codex `gpt-6.1-terra`, branch
  `t3/fix-mixed-hunk-deletions`, started at `4a72848`.
- Antigravity dashboard QA was requested in a separate read-only checkout.
- Docker, Podman and bubblewrap are absent here. External Fireworks and Nexus
  credentials remain pending human setup.
- Existing 33 tests and three focused live-generation tests passed. The
  three-generation local fixture benchmark completed at all four populations.
  Raw output is in `.andon/phase2-benchmark.json` and must be copied into the
  handoff. No live API calls or host permission changes were made.

Next: integrate sandbox and mixed diff worker commits, evaluate remaining
reliability and performance issues, run exact final independent review, and
update the morning handoff with setup commands and actual measurements.

### Phase 2 handoff complete

The rootless executor and mixed diff workers committed `a3449f5` and
`dd1b682`, integrated as `8159c1f` and `3c4fad0`. Manager follow-ups pinned
the baseline snapshot and live image, added receipt scope, recorded interruption
as unverified, and documented the opt-in smoke runner. Exact reviewed application
SHA `ade3d09b1668cddcbfca8dde32f6e0fa85432b8c`.

Independent review passed 51 focused regressions with no confirmed P0/P1
finding. The full local suite passed 70 tests on Python 3.11 and 3.14, 22
checkout and rework tests, 12 frontend tests, type checking, the build, lint,
formatting and audit. All five recorded runs replayed. The three-generation
40-mutation local benchmark completed 120 test executions in 9.584 seconds.

The available environment has no Docker runtime or Fireworks configuration.
Live runtime, costs, provider telemetry, and Nexus routing require human
setup. See `MORNING_HANDOFF.md` for exact operator commands and worker records.

## Phase 3 live activation

Readiness audit started on clean `andon/overnight` at
`c0f3236089514429609f4c3560389b5ac42eefb6`. The diff from the independently
reviewed `ade3d09b1668cddcbfca8dde32f6e0fa85432b8c` contained only
`MORNING_HANDOFF.md`, `STATUS.md`, and `TASKS.md`. The local regression suite
passed all 70 tests and Ruff passed. The project briefing file was absent.
The in-repo product and integration docs supplied the project context.

The local settings resolve to mock inference and a disabled sandbox. The
ignored `.env` is absent. The Fireworks key, swarm, judge and standard model
settings, pricing, and Docker socket and image settings are unset. The
Fireworks endpoint resolves to the application default. The judge deployment
also handles rework orders. Nexus routing is unverified. The local CLI is
absent, T3 exposes no Nexus provider entry, and T3 reports Claude Code as
unauthenticated.

The workspace sees eight CPUs, 15 GiB RAM, about 12 GiB available during the
audit, and 117 GiB free disk. This cgroup reports no direct CPU or memory cap.
Andon defaults to four test workers and 32 inference requests in flight.
The execution environment reports cgroup v2 but has no Docker CLI or local
Docker socket. Its user-namespace probe returned `Operation not permitted`.

Next step is selecting or provisioning the unprivileged rootless Docker
execution host. Then verify the actual container controls with inert fixtures
before configuring the first live smoke run. Stage 4 and higher workload
sizes require explicit inference authorization. Live sandbox behavior and
provider measurements remain pending.

## Reviewed-demo live backend

The VM approach was superseded by the reviewed-demo backend on
`andon/demo-ast`. The original `andon/overnight` branch remains at
`fe6e9b9d1d8bb223bbc96f22b7cf5ceeefd668f1`.

Application commit `8bea297d68528fca46c05820bd188d588fbfe9a1` passed 83
backend tests locally and in an independent isolated review. The review
found no blocking code issue. The architecture and task documentation
reflect its two follow-ups. The mocked Fireworks smoke generated a
non-catalog refund comparison change, passed both edit validation checks,
and was killed by the actual covering checkout test. The working checkout
was preserved. The mock stop, rework and comparison run still completed.
Actual Fireworks deployment and inference behavior remain pending authorization.

<t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A31cf2352-4919-48f7-9ea4-b4897b257cc7%3Adelegate-task%3A4ae19686-1548-49ac-8e3a-45bd1f2bbaf9>

## Nexus Auto activation

Nexus CLI v0.12.9 reported a signed-in account with encrypted credential
storage and a credential expiry of 2026-12-25. The smoke process used the
official stored-key export in memory, the official Chat Completions endpoint,
model `auto`, and the Fireworks-only routing header. Automatic retries were
disabled.

The authorized run `r_a954ba0cf88f489c` passed baseline coverage and made one
generation request. Fireworks reported `deepseek-v4p1-flash-1214-ultrafast`,
247 prompt tokens and 300 completion tokens. The request took 1,251 ms and the
run took 1,798 ms. The response used the full generation budget and failed
instruction validation. The receipt is unverified. No judge request or mutant
test ran. A dollar cost was unavailable.

The follow-up gives Nexus Auto a 1,024-token minimum completion budget and
reports output exhaustion and missing visible content explicitly. Mocked
regressions cover routing, served-model reporting, disabled retries, and
truncation. A second live attempt awaits authorization.

### Authorized second Nexus Auto smoke

Run `r_4b9514fa96cc472b` completed live generation, equivalence judgment,
reviewed selected pytest execution, and rework. All three calls were
served by `deepseek-v4p1-flash-1214-ultrafast` and finished with `stop`.
Andon recorded 539 prompt tokens and 690 completion tokens, of which 409
were reasoning tokens. Inference took 2,961 ms in total and the full run
took 3,717 ms. Dollar cost was unavailable.

Fireworks independently proposed changing the reviewed refund comparison
from `>` to `>=`. It survived the covering tests, and Andon issued a cord
verdict and a model-generated boundary rework order. The rendered patch
matches catalog case `m201`. The live path generated the instruction from
Fireworks and does not load the fixture catalog. The authoritative checkout
was unchanged. Receipts and events are under the ignored run directory
`.andon/nexus-smoke-yhwvhr83`.

## Controlled ten-attempt Nexus Auto validation

Recorded live run `r_37cccb626e4648b7` used one generation, ten concurrent
generation attempts, Fireworks-only routing, zero retries, the reviewed-demo
runner, a request cap of 21, and a rework-model cap of one. Ten generation
requests began within 22 ms. The run made 11 HTTP requests, including one
equivalence judgment. Ten requests were served by
`deepseek-v4p1-flash-1214-ultrafast` and one by `glm-5p3`. Every request
returned HTTP 200 with finish reason `stop`. Usage was 3,799 prompt and 5,017
completion tokens, including 3,845 reasoning tokens. Dollar cost was unavailable.

One valid zero-refund mutant ran and was killed. Nine generation responses
failed strict structured-response handling. The run produced no valid duplicate or survivor. Scent evaporated to 0.05 and the specialist
weight for the killed null mutation dropped to about 0.110. The receipt
correctly reported an unverified inspection in 3.188 seconds. The new
diagnostics identify schema failure types on future runs without storing
response contents. Deduplication and rework limits passed mocked checks.

The dashboard tests verified the actual live event log and its server replay.
The original run is preserved in `fixtures/events/live-nexus-swarm10.jsonl`.
A private Claude Code configuration, locally installed binary, Nexus key
helper, and separate reviewed checkout are ready for the builder trial.
An offline rehearsal applied the reviewed test overlay and killed the
earlier live survivor in a passing reinspection with zero inference calls.
Claude Code did not run a builder session.

## Builder trial and structured generation follow-up

The isolated Claude Code builder used Nexus Auto with Fireworks-only routing.
It completed two turns in 1.812 seconds using
`deepseek-v4p1-flash-1214-ultrafast`, 1,166 input tokens, 812 cache-read
tokens and 111 output tokens. It applied the reviewed overlay and changed
no production code. Reinspection `r_d4bf323bbb934fad` passed in 724 ms,
killing the earlier live refund survivor with zero model calls.

The nine historical generation rejects from `r_37cccb626e4648b7` share
the same generic diagnostic after HTTP 200 and `stop`. Response text and
schema error codes were unavailable for individual classification. The
offline fix uses a JSON Schema response with numbered, allowlisted sites
and retains all local checks. The next validation needs authorization.

## Numbered-site live checkpoint

Live application commit `d1266a2` produced run `r_4adf598175ac4442`.
One Fireworks-only Nexus Auto generation used 16 of the 21 authorized requests.
Seven of ten passed schema, site and AST checks. Three generation outputs
truncated at 1,024 completion tokens. Two valid patches were duplicates.
Five unique mutants reached covering tests, yielding two killed and three
survivors. The receipt records CORD and incomplete inspection after 12.240 s.
The 80% threshold was missed and live testing stopped. The replay and receipt
are in `fixtures/`, along with the earlier successful builder reinspection
receipt. Existing recordings and the isolated builder workspace are preserved.

## Reduced reasoning effort checkpoint

Application commit `a963d58` produced run `r_256dcd519c76447d` with
generation `reasoning_effort=low`. Ten passed validation, eight were unique,
four were killed and four survived. The completed CORD run used 19 of 21
authorized requests and took 5.781 s. There were zero truncated responses.
Rework schema alignment was implemented after the comparison and verified
offline. The new receipt and replay are under `fixtures/`. The prior live
receipts, builder evidence and review history are intact. Live work stopped.

## Repeatability and multi-generation checkpoint

The repeat run `r_76d510eaaef64b84` at `b6086dc` passed 10/10 validation,
evaluated seven and found four survivors in 5.499 s with 18 authorized calls.
Its valid model-written rework order was accepted under the revised schema.
The gated three-generation run `r_310856fa789b4f47` at `b498189` passed
28/30 validation, with 18 duplicates, nine evaluated, and six survivors in
11.778 s with 41 authorized calls. Thirteen duplicates link across
generations. A two-parent child passed local validation but its judge
truncated. A single-parent escalation reached tests and survived. Final
verdict is CORD with the generation 2 incomplete diagnostic. Both receipts
and replays are recorded. Live work stopped as authorized.

The 103-test Python suite and dashboard checks passed. Both recorded runs
replayed successfully. Independent review completed at evidence checkpoint
`b8f5c63` with application code from `b498189`. The reviewer passed 49 focused
offline tests and Ruff, and validated all 17 recorded distinct patches.
The open findings cover patch-grounded rework and dashboard display of raw
lineage and rejection details. Application files still match the review.
<t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A57df8c6b-1e43-4586-803f-705c15fc4e7a%3Adelegate-task%3Ac3798df5-d5fc-4520-8fce-3c28832f2f90>
