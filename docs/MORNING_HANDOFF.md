# Andon morning handoff

## Low-effort repeatability and three-generation validation

Both authorized runs used Fireworks-only Nexus Auto, generation effort
`low`, no retries, the revised rework schema, and the reviewed checkout
executor. Judge and rework effort used provider defaults. The seed, task,
10-way inference concurrency and generation budget matched the earlier
low-effort trial. The second run added replay metadata for scheduled parents
and duplicate lineage. The checkout bytes were unchanged.

| Metric | Repeatability | Three generations |
| --- | ---: | ---: |
| Application commit | `b6086dc` | `b498189` |
| Run | `r_76d510eaaef64b84` | `r_310856fa789b4f47` |
| Attempts | 10 | 30 |
| Passed schema, site and AST validation | 10/10 | 28/30 |
| Distinct AST-valid patches sent to judge | 7 | 10 |
| Duplicates | 3 | 18 |
| Judged equivalent | 0 | 0 |
| Killed / survived by real tests | 3 / 4 | 3 / 6 |
| Generation median / max request latency | 1.740 s / 2.564 s | 1.486 s / 3.354 s |
| Total inspection wall time | 5.499 s | 11.778 s |
| Requests used / authorized | 18/21 | 41/61 |
| Prompt / completion / reasoning tokens | 8,907 / 4,308 / 3,339 | 24,145 / 12,323 / 10,381 |
| Verdict | CORD | CORD, incomplete at generation 2 |

Reasoning tokens are included in completion tokens. Repeatability generation
used 7,337 prompt tokens and 2,932 completion tokens, including 2,438
reasoning tokens. Three-generation mutation generation used 21,814 prompt
tokens and 9,395 completion tokens, including 8,057 reasoning tokens. All
responses received HTTP 200. The repeat used
`deepseek-v4p1-flash-1214-ultrafast` 16 times, `glm-5p3` once, and
`glm-5p3-flash` once. All 41 three-generation requests used
`deepseek-v4p1-flash-1214-ultrafast`. The receipts have per-call served
models, finish reasons, HTTP status and token counts. No billing cost was
returned.

The revised rework schema returned one accepted model-written order in
each run. The one-order inference limit supplied three local orders in
the repeat and four in the three-generation run. The additional survivor
in the latter shared a rework region and specialist with another survivor
and was grouped by the existing rework deduplication.

### Cross-generation evidence

| Generation | Passed AST | Duplicate | Killed | Survived | Wall time |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 5 | 2 | 3 | 3.236 s |
| 2 | 8 | 6 | 0 | 1 | 4.629 s |
| 3 | 10 | 7 | 1 | 2 | 2.408 s |

- Refund lines 37 and 39 attracted 3/10 targets in generation 1. Survivors
  raised both lines to 2.05 after evaporation lowered their baseline to
  0.05, and generation 2
  targeted them in 8/10 jobs, including five fresh selections. The
  generation 2 survivor at line 44 raised its scent to 1.025. This line
  received 4/10 targets in generation 3, up from 1/10 in generation 2.
- After generation 1, arithmetic and state had weights of 19.48% and
  17.66%, and accounted for six generation 2 jobs including the three
  parent-derived jobs. Null rose from 14.03% to 17.29% after its
  generation 2 survivor. Generation 3 scheduled two null jobs, one inherited
  from that survivor and one drawn from the updated weights.
- Generation 2 scheduled three two-parent jobs using live generation 1
  survivors. Two generation calls truncated. The third produced a new
  two-region AST-valid patch, `m_2_1`, but its equivalence response
  truncated. No two-parent child reached tests. Generation 3 had one
  eligible survivor and its single-parent escalation `m_3_0` survived
  the covering tests. All three truncations occurred at the existing
  1,024-token completion budget. The incomplete-inspection message
  remained on the CORD receipt.
- Six generation 2 duplicates matched generation 1 patches. All seven
  generation 3 duplicates matched prior patches, four from generation 1
  and three from generation 2. The replay records each match with
  `duplicate_of`.

Verification passed for 103 Python tests, Ruff, 14 dashboard tests,
TypeScript, the dashboard build, and Prettier. Both replay logs were read back
through the event store and checked against their receipts, including the
13 cross-generation duplicate links and prior survivor parent references.

The mock-tested crossovers still provide the reproducible backup for display.
In the live evidence, label crossover as scheduled and AST-validated, and
the test outcome as unavailable. The real single-parent escalation can be
shown through its surviving test outcome. When explaining exact business
behavior, use the patch and test verdict as evidence. One live rationale
described the direction of the changed comparison incorrectly.

### Independent review

A fresh Codex reviewer using `gpt-6.2-sol` completed an isolated review of
integration checkpoint `b8f5c63a2147c87c83fba139bfd29af52fa5d42a`.
The application, dashboard, executors, tests and dependencies matched the
live application checkpoint `b4981896e371d394dfcb2dfdcfd428bae2bb8913`.
The reviewer passed 49 focused offline tests and Ruff, ran the production AST
validator on all 17 recorded distinct patches, and reconciled the 59 requests,
verdicts, lineage and usage against the receipts and replays. Live routing and
covering-test outcomes were checked against those historical artifacts.

- **P2. Ground rework in the patch.** The rework prompt and local fallback can
  inherit an incorrect rationale. In `m_1_3`, tightening `>` to `>=`
  rejects a refund equal to the remaining balance. The accepted order focused
  on exceeding the balance and missed equality. For submission, use the
  earlier refund-boundary builder trial as the rework demonstration.
- **P3. Surface replay lineage and rejection details in the dashboard.** The
  reducer omits scheduled parents and keeps generic rejection reasons. Use the
  raw JSONL for parent selection, duplicate links, and the distinction between
  generation and judge truncation.

The findings remain open on the reviewed application checkpoint.
<t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3A57df8c6b-1e43-4586-803f-705c15fc4e7a%3Adelegate-task%3Ac3798df5-d5fc-4520-8fce-3c28832f2f90>

### Submission tasks

1. Use the repeatability replay to show schema reliability and the live
   rework order. Use the multi-generation replay to show targeting,
   lineage, and deduplication alongside its incomplete warning.
2. Preserve the original successful builder trial and its zero-inference
   reinspection receipt for the test-only rework demonstration.
3. Capture or export the Nexus dashboard's account-side usage for the
   submission if required. The repository receipts preserve endpoint
   evidence and do not establish billed cost.
4. Use the verified local mock recording as the backup for the complete
   stop-to-ship story. Standard-versus-Ultra-fast comparison remains
   unmeasured live. No larger swarm is authorized.

```bash
uv run --locked andon replay fixtures/events/live-nexus-low-repeat10.jsonl --speed 5
uv run --locked andon replay fixtures/events/live-nexus-low-three-by-ten.jsonl --speed 5
```

[Repeatability receipt](../fixtures/receipts/r_76d510eaaef64b84.json)
· [Three-generation receipt](../fixtures/receipts/r_310856fa789b4f47.json)
· [Builder reinspection receipt](../fixtures/receipts/r_d4bf323bbb934fad.json)

## Low-effort Nexus Auto comparison

Run `r_256dcd519c76447d` used application commit `a963d58` and changed only
the generation request's effort from omitted to `low`. Task, seed, numbered
sites, JSON Schema, 1,024-token completion budget, one generation of ten,
reviewed checkout executor, provider routing and retry settings matched the
baseline. Judge and rework effort remained at provider defaults. It used 19
of 21 authorized calls, including eight equivalence calls and one rework call.

| Metric | Provider default | Generation effort low |
| --- | ---: | ---: |
| Passed generation schema, site and AST validation | 7/10 | 10/10 |
| Unique valid mutants reaching tests | 5 | 8 |
| Duplicates per generation attempt | 2/10 | 2/10 |
| Judged equivalent | 0 | 0 |
| Killed / survived | 2 / 3 | 4 / 4 |
| Generation reasoning tokens, mean per request | 470.1 | 316.2 |
| Generation reasoning tokens, median per request | 276.5 | 345.5 |
| Generation completion budget exhausted | 3/10 | 0/10 |
| Generation request latency, median / max | 1.540 s / 10.308 s | 1.764 s / 2.963 s |
| All inference latency, median / max per request | 1.459 s / 10.308 s | 1.627 s / 2.963 s |
| Total inspection wall time | 12.240 s | 5.781 s |
| Verdict | CORD, incomplete generation | CORD, completed generation |

Low-effort usage was 8,891 prompt tokens and 5,333 completion tokens,
including 4,115 reasoning tokens. Generation used 7,337 prompt and 3,711
completion tokens, including 3,162 reasoning tokens. All 19 responses returned
HTTP 200 and finished with `stop`. Fireworks returned no billing amount.

All ten low-effort generation responses were served by
`deepseek-v4p1-flash-1214-ultrafast`. The baseline generation route served
nine from that model and one from `glm-5p3`. The ten low-effort calls establish
Nexus Auto acceptance of `low` on the observed generation route. They do
not verify forwarding or application on GLM 5.3. Fireworks documents DeepSeek
V4.1's default as `high` and its lower tier as `low`. The API references
describe several GLM variants and provide no separate reasoning map for GLM
5.3. Nexus also uses effort as a routing signal. This single comparison has a
different route mix, so it does not isolate the cause of the latency change.
[Fireworks Chat Completions reference](https://docs.fireworks.ai/api-reference/post-chatcompletions)
· [Nexus Auto effort documentation](https://docs.fireworks.ai/nexus/auto#cost-and-effort)

The previous rework failure was three unexpected fields in a response to the
JSON object prompt. This comparison used the same prompt and received one
valid model-written order. After the experiment, the prompt was aligned with
the strict single-field JSON Schema. Mock tests cover the exact request shape,
invalid extra fields, local fallback, truncation even with parseable content,
and explicit provider rejection of the effort field without resubmission.
The new rework schema has no live result yet. The full Python suite passed
103 tests, Ruff passed, and the CLI replay verified all 31 events.

```bash
uv run --locked andon replay fixtures/events/live-nexus-low-swarm10.jsonl --speed 10
```

The 80% target was met. A separately authorized replication at the same size
is justified to measure repeatability and identify routing effects before
considering a larger population. The one authorized run is complete.
[Live receipt](../fixtures/receipts/r_256dcd519c76447d.json)
· [Live replay](../fixtures/events/live-nexus-low-swarm10.jsonl)

## Numbered-site live swarm validation

Run `r_4adf598175ac4442` used application commit `d1266a2`, Fireworks-only
Nexus Auto, provider-default reasoning effort, zero retries, and the reviewed
checkout executor. It made 16 of the 21 authorized requests. Peak inference
concurrency was 10. All requests received HTTP 200.

| Validation stage or outcome | Count |
| --- | ---: |
| Passed JSON Schema validation | 7 / 10 |
| Passed site resolution and allowlisted replacement checks | 7 / 10 |
| Passed local patch and full AST validation | 7 / 10 |
| Unique valid mutations | 5 |
| Duplicate mutations | 2 |
| Judged equivalent | 0 |
| Killed by covering tests | 2 |
| Survived covering tests | 3 |

The 8-of-10 threshold was missed. The receipt verdict is CORD, with an
incomplete-inspection message. Three confirmed survivors justified stopping the
line. Scent rose to 2.05 on the refund limit and running-total lines. Boundary,
state and arithmetic weights rose to 17.04% each and logic fell to 8.27%.

| Generation rejection | Stage | Diagnosis |
| --- | --- | --- |
| `m_1_0` | Generation | Finish reason `length`. 1,024 of 1,024 completion tokens were reasoning. |
| `m_1_4` | Generation | Finish reason `length`. 1,024 of 1,024 completion tokens were reasoning. |
| `m_1_6` | Generation | Finish reason `length`. 980 of 1,024 completion tokens were reasoning. |
| `m_1_2`, `m_1_8` | Deduplication | Identical patched-source fingerprints matched earlier valid candidates. |

All seven completed generation responses passed every validation stage. The
single rework call finished with `stop` and failed its strict response schema
with three `extra_forbidden` errors. The receipt used the local rework fallback
for all three survivors. Diagnostics retain safe paths and codes and omit raw
rejected payloads.

| Phase | Requests | Prompt tokens | Completion tokens | Reasoning tokens included in completion |
| --- | ---: | ---: | ---: | ---: |
| Generation | 10 | 7,064 | 5,112 | 4,701 |
| Equivalence | 5 | 972 | 979 | 681 |
| Rework | 1 | 137 | 671 | 427 |
| **Total** | **16** | **8,173** | **6,762** | **5,809** |

Generation requests took 1.397–10.308 s each, with a 1.540 s median and
a 10.330 s concurrent request span. Total inspection wall time was 12.240 s.
Nexus served `deepseek-v4p1-flash-1214-ultrafast` 14 times and `glm-5p3`
twice. The 10.308 s generation request was a truncated `glm-5p3` response.
No billing amount or cost estimate was available. Per-request timing, finish
reasons and usage are in the [receipt](../fixtures/receipts/r_4adf598175ac4442.json).
The [builder reinspection receipt](../fixtures/receipts/r_d4bf323bbb934fad.json)
preserves the earlier successful test-only rework for submission.

```bash
uv run --locked andon replay fixtures/events/live-nexus-schema-swarm10.jsonl --speed 10
```

Verification passed for 98 Python tests and Ruff, 14 dashboard tests and
Prettier, and CLI replay of the new log through the dashboard event reducer.

The run used the authorized allowance once. Any further inference requires
new authorization. The measured truncations account for all three validation
failures in this run.

## Builder trial and generation reliability

The isolated Claude Code worker used the authenticated Nexus helper with
Fireworks-only routing. Its permitted tool action copied the reviewed
boundary overlay into `tests/test_refund_rework.py`. The session used two
turns and finished in 1.812 seconds, including 1.766 seconds of API time.
Both assistant responses reported `deepseek-v4p1-flash-1214-ultrafast`.
Claude Code reported 1,166 input tokens, 812 cache-read tokens, and 111 output
tokens. Its dollar estimate has unknown cost basis. Actual billing was
unavailable. The agent made no tracked file changes and created only the
approved test file.

Reinspection `r_d4bf323bbb934fad` reused the earlier live refund survivor.
The exact-remaining and sequential-refund regressions killed it. The result
was PASS in 724 ms, with zero inference calls. The prepared disposable
checkout still has the expected original refund diff against its synthetic
baseline. A byte comparison confirmed that its production file matches
the authoritative checkout.

### Diagnosis of the ten-attempt run

The historical log associates nine invalid generation outcomes with one
generic response error. All generation requests got HTTP 200 and finish
reason `stop`. The artifacts preserve token counts, served models and
the generic rejection details. They contain neither the raw responses nor
Pydantic failure types. The nine individual failures therefore cannot
be assigned exact parser or schema categories. Across the ten generation
responses, 3,733 of 4,836 completion tokens were recorded as reasoning
tokens. The logs do not support a truncation diagnosis for this run.

### Offline changes and next live check

Generation now uses JSON Schema and a shorter instruction object. It
advertises numbered sites and their allowed replacements, then resolves
them locally before the existing syntax, AST and snapshot checks. Tests
cover missing fields, unexpected fields, wrong types, non-JSON text,
missing content and unlisted edits. These cases exercise possible failure
modes. The historical logs cannot establish which ones occurred.

Fireworks documents [JSON Schema mode](https://docs.fireworks.ai/structured-responses/structured-response-formatting)
on Chat Completions and [Nexus Auto on Chat Completions](https://docs.fireworks.ai/nexus/apis-and-sdks).
It documents [reasoning effort controls](https://docs.fireworks.ai/api-reference/post-chatcompletions)
and notes that thinking-only models can reject disabled reasoning. The
generation-only `FIREWORKS_GENERATION_REASONING_EFFORT` option accepts
`none` and `low`. It is unset by default. The new JSON Schema request and
optional effort setting have been exercised with mocked responses.

For a separately authorized validation, use one generation of 10 attempts,
Fireworks-only Nexus Auto, the reviewed-demo backend, no retries, and a cap of
21 inference requests with at most one rework request. Leave reasoning effort
unset on the first schema validation so the request isolates that change.
Require at least eight of ten proposals to pass schema, site and AST checks
before any scaling. Report duplicate counts independently from valid
proposals. A later controlled run can assess lower reasoning effort once
the schema behavior is established.

## Controlled ten-attempt swarm and builder trial

Run `r_37cccb626e4648b7` started ten generation requests within 22 ms.
It completed in 3.188 seconds. The generation calls took 1.253–1.888 seconds
each, with a 1.495-second median. The equivalence request took 0.795 seconds.
The run used 11 of 21 permitted requests, 3,799 prompt tokens and 5,017
completion tokens. All finish reasons were `stop`. Per-request details are
below. Dollar cost was unavailable.

| Request | Served model | Latency | Prompt | Completion | Reasoning |
| --- | --- | ---: | ---: | ---: | ---: |
| Generation 1 | `deepseek-v4p1-flash-1214-ultrafast` | 1603.8 ms | 354 | 408 | 347 |
| Generation 2 | `deepseek-v4p1-flash-1214-ultrafast` | 1253.0 ms | 358 | 253 | 149 |
| Generation 3 | `deepseek-v4p1-flash-1214-ultrafast` | 1858.8 ms | 388 | 793 | 573 |
| Generation 4 | `deepseek-v4p1-flash-1214-ultrafast` | 1284.9 ms | 353 | 257 | 157 |
| Generation 5 | `deepseek-v4p1-flash-1214-ultrafast` | 1711.1 ms | 373 | 664 | 558 |
| Generation 6 | `deepseek-v4p1-flash-1214-ultrafast` | 1308.6 ms | 386 | 564 | 438 |
| Generation 7 | `deepseek-v4p1-flash-1214-ultrafast` | 1385.4 ms | 384 | 486 | 351 |
| Generation 8 | `deepseek-v4p1-flash-1214-ultrafast` | 1386.1 ms | 353 | 398 | 302 |
| Generation 9 | `glm-5p3` | 1887.5 ms | 292 | 76 | 0 |
| Generation 10 | `deepseek-v4p1-flash-1214-ultrafast` | 1888.4 ms | 384 | 937 | 858 |
| Equivalence | `deepseek-v4p1-flash-1214-ultrafast` | 794.8 ms | 174 | 181 | 112 |

One accepted candidate allowed a zero-cent refund. Its covering test killed
it. Nine generation responses failed strict structured-response handling.
Live mutation diversity and deduplication remain unverified at this size.
The receipt was unverified. The recorded dashboard replay preserves the
killed candidate, rejection counts, scent and specialist updates, and verdict.

```bash
uv run --locked andon replay fixtures/events/live-nexus-swarm10.jsonl
```

The isolated builder trial is staged under `.andon/nexus-builder-uxemhikv`.
The launcher uses Claude Code 2.1.352 and a dedicated configuration directory.
It selects Nexus Auto with Fireworks-only routing and retrieves the stored
credential via the Nexus key helper. Existing provider settings are outside
that directory. Stop using the launcher to revert. Its task file references
the earlier live survivor `r_4b9514fa96cc472b` and requests the exact reviewed
refund test overlay. The checkout digest admits the reviewed overlay bytes.

The builder launch itself needs inference authorization. After the builder
changes only the tests, run the offline reinspection helper, which uses
the prior live receipt and real tests with a network-denying transport:

```bash
uv run --locked python .andon/nexus-builder-uxemhikv/reinspect.py
```

A disposable rehearsal passed and killed the earlier survivor with zero
model calls. The staged weak checkout returned cord in the offline recheck before the
successful live builder trial documented above.

## Nexus Auto live verification

Run `r_4b9514fa96cc472b` verified the single-mutation path with a 1,024-token
budget, Fireworks-only routing, retries disabled and the reviewed-demo
executor. The three requests returned HTTP 200 from
`deepseek-v4p1-flash-1214-ultrafast` with finish reason `stop`.

| Request | Latency | Prompt tokens | Completion tokens | Reasoning tokens |
| --- | ---: | ---: | ---: | ---: |
| Generation | 1,126 ms | 277 | 275 | 211 |
| Equivalence judgment | 814 ms | 122 | 123 | 76 |
| Rework | 1,021 ms | 140 | 292 | 122 |

The full run took 3,717 ms. Fireworks proposed changing `>` to `>=` in
the remaining-refund comparison. The edit passed AST checks and survived
the real covering tests. Andon issued a cord receipt and suggested testing
both the exact remaining balance and one cent above it. The live path
generated the instruction directly and bypassed the catalog. The rendered
patch coincides with reviewed fixture `m201`. No dollar cost was available.
The run files are in `.andon/nexus-smoke-yhwvhr83`.

For a dedicated builder, use a separate Claude Code configuration directory
and scope Nexus to that settings file with `--settings-path`. Credential
helper mode can keep the key in Nexus storage. Use a dedicated session and
verify its settings before enabling an inspection hook. Scoped `nexus claude off`
restores the worker settings when the connection is removed.

## First Nexus Auto attempt

Nexus CLI v0.12.9 has an authenticated encrypted-file credential. The first
authorized Andon smoke used `auto` and the Fireworks-only Nexus provider
header at the standard Fireworks Chat Completions endpoint. It used the
stored credential for that process only. Fireworks reported
`deepseek-v4p1-flash-1214-ultrafast` for its one generation request, which took
1.251 seconds and used 247 prompt and 300 completion tokens. Baseline tests
passed. The response used the full 300-token allowance and produced no
valid mutation instruction. Run `r_a954ba0cf88f489c` is unverified. No mutant
or judge ran. A dollar cost was unavailable.

Andon now records the served model, can disable retries, and allows at
least 1,024 completion tokens on short Auto requests. It retains structured
JSON validation and the reviewed-demo execution restrictions. A second
live attempt requires separate authorization.

## Fireworks activation on the existing T3 host

The `andon/demo-ast` branch adds `ANDON_SANDBOX_BACKEND=reviewed-demo`.
This is an opt-in local path for the built-in weak and reworked checkout
snapshots. It uses the existing Fireworks instruction schema and swarm.
Each proposal names one or two existing tokens. Andon renders the changes
and checks that the full Python AST differs only at approved operator or
literal positions. Before running pytest, the executor verifies the pinned
snapshot and reconstructs and checks the patch again. The test subprocess
runs in a disposable copy with a reduced environment and resource limits.

AST validation controls which edits Andon admits. It provides no filesystem
or network sandbox. This path relies on the reviewed checkout and its pinned
tests. Rootless Docker remains the advanced execution backend. Mock runs
continue to use the reviewed mutation catalog.

Use the ignored `.env` or a secure environment for `FIREWORKS_API_KEY`.
Set `FIREWORKS_JUDGE_MODEL` to a deployment available to your account. It
also writes rework orders. Set `FIREWORKS_SLOW_MODEL` to your standard
generator deployment. Set `FIREWORKS_SWARM_MODEL` only when you have a
verified Ultra-fast deployment ID for the default live route. Keep
`FIREWORKS_BASE_URL` at the Fireworks default unless your deployment
requires a different Fireworks endpoint.

After authorizing inference, start with a single mutation in a disposable
copy of the existing checkout. The smoke script limits the Git diff to one
refund comparison while retaining the built-in runnable snapshot.

```bash
uv sync --locked
ANDON_INFERENCE_MODE=live ANDON_SANDBOX_BACKEND=reviewed-demo \
  ANDON_GENERATIONS=1 ANDON_POPULATION=1 ANDON_GEN_DEADLINE_MS=20000 \
  uv run --locked python scripts/live_smoke.py --allow-live --no-ultra
```

For a verified Ultra-fast deployment, omit `--no-ultra`. To inspect the full
reviewed checkout after authorizing that workload, run:

```bash
ANDON_INFERENCE_MODE=live ANDON_SANDBOX_BACKEND=reviewed-demo \
  uv run --locked andon run --repo demo/checkout --base demo-base --no-ultra \
  --task "Verify integer-cent partial refund boundaries"
```

Read the receipt path printed by the CLI. Exit 0 indicates a passing
inspection, exit 1 indicates a survivor, and exit 4 indicates an unverified
inspection. Model calls and available usage are recorded when Fireworks
returns them. This integration used mocked Fireworks responses.

## Phase 3 readiness checkpoint

The audit started on clean `andon/overnight` at
`c0f3236089514429609f4c3560389b5ac42eefb6`. The application matches the
independently reviewed commit `ade3d09b1668cddcbfca8dde32f6e0fa85432b8c`.
All 70 local tests and Ruff passed.

There is no configured Fireworks key or deployment ID in this environment.
Andon uses `FIREWORKS_JUDGE_MODEL` for both equivalence and rework orders.
Use the exact deployment IDs from the authorized account and confirm
Ultra-fast entitlement separately. Nexus routing is unverified, and the
configured Claude Code provider requires authentication.

Start by identifying the rootless execution host. This workspace has no
Docker CLI or socket, and the user-namespace probe is denied despite cgroup
v2 support. The existing rootless setup commands below apply on a host where
rootless Docker is supported. Once a host is available, verify container
identity, file and credential visibility, network isolation, resource limits,
timeout cleanup, and checkout integrity with inert inputs. The first live
Fireworks smoke run requires separate authorization. See `STATUS.md` for
the environment audit and available capacity.

## Phase 2 integration

Baseline `4a72848ed193296fdf02e84bdab1e7146ab38b4d`. The application is on
`andon/overnight`. The final independently reviewed application SHA is
`ade3d09b1668cddcbfca8dde32f6e0fa85432b8c`. Only handoff documentation
follows that application commit.

| Area | Readiness |
| --- | --- |
| Dynamic live generation | Implemented and mock-tested. Fireworks receives intent, specialist style, changed lines, and optional parent mutations. It proposes bounded token changes within ordinary Python business logic. Andon validates scope and syntax, deduplicates, judges equivalence and generates test rework orders. |
| Sandbox | Implemented and mock-tested. Live baseline and mutant tests share the opt-in rootless Docker path. Local daemon, image and enforceable limits are checked before inference. The gate pins the image ID and checks the source snapshot digest against the baseline. |
| Scope and reliability | Verified locally. Mixed diffs list replacements and unpaired deletions. Uncovered statements, incomplete waves, interruption and unavailable execution cannot yield a passing receipt. |
| Mock demo and dashboard | Verified locally. The stop, rework and ship demo still passes. All three generated recordings and both bundled dashboard runs replay with mock and recorded labels. |
| Live-verified behavior | Pending. This host exposes neither Docker, Podman, nor bubblewrap. Fireworks and Nexus setup remain pending. |
| General mutation scope | The live editor supports bounded numeric, arithmetic, comparison and boolean edits in covered business-rule functions. Arbitrary code replacement and security-sensitive mutation generation are outside this implementation's scope. |

The executor uses a read-only snapshot, private bounded scratch space, a non-root
container user, no networking, dropped capabilities, no new privileges, CPU,
memory and PID limits, and deadline-driven teardown. No host socket, original
checkout, or host HOME is mounted into the container. Common project credential
files are excluded from live snapshots. The project and approved image still
supply the pytest code and assertions. Rootless containers share the host
kernel. Verify the real runtime on the intended deployment host before
processing untrusted checkouts.

## Phase 2 verification results

- 70 Python tests passed independently on Python 3.11 and 3.14. Checkout and
  rework tests passed all 22 cases. Ruff lint and formatting checks passed.
- 12 dashboard tests, TypeScript checking, the production build, formatting,
  and npm audit passed. The audit reported zero findings.
- All three generated JSONL recordings and the bundled two-run recording
  replayed in order with mock and recorded metadata preserved.
- Independent review ran 51 focused tests at the exact application SHA and
  found no confirmed P0 or P1 issue in its static and mocked-test scope.

## Local measurements

The benchmark ran on the existing reviewed fixture subprocess backend with
four workers. It cycles a deterministic pool of reviewed cases to reach each
population, times three consecutive batches, and emits actual JSONL events.
It makes zero model calls and adds zero simulated inference latency. These
measurements describe this host's local subprocess path. Rootless Docker and
Ultra-fast performance are pending.

| Population per wave | Test executions | Three-wave wall time | Peak workers |
| --- | ---: | ---: | ---: |
| 1 | 3 | 0.804 s | 1 |
| 10 | 30 | 2.509 s | 4 |
| 20 | 60 | 4.209 s | 4 |
| 40 | 120 | 9.584 s | 4 |

Diff processing took 9.54 ms. Cold coverage took 444.59 ms. Warm cached
coverage took 6.59 ms. The 40-case waves took 3.065, 3.236, and 3.283 seconds.
Across all 120 jobs, snapshot initialization summed to 530 ms, subprocess
startup 76 ms, pytest execution 36,549 ms, and event emission 126 ms. The worker
times overlap. Selected pytest execution dominated. The benchmark does not
measure model orchestration, candidate generation, or real Docker startup.

```bash
uv run python scripts/benchmark_local.py --generations 3 --workers 4
```

## Morning live setup

1. Ask the host administrator to provision rootless Docker with cgroup v2 CPU,
   memory, swap and PID controls on the unprivileged Linux account authorized
   to run Andon. Run the commands below on that account after confirming the
   socket path. This build step may download the base image and dependencies.
2. Use the Fireworks console to provision the Ultra-fast deployment and note its
   exact ID. Obtain the corresponding standard deployment ID and the judge
   deployment ID. Keep the key and model settings in the ignored local `.env`.
3. Authenticate Nexus and the Claude Code integration for your account. Use
   `nexus auto` from the supported builder session and confirm its routing on
   the Nexus dashboard. Enable the Stop hook manually by copying the
   `hooks.Stop` entry from `examples/claude-stop-hook.json` into the project's
   `.claude/settings.json` after the smoke inspection succeeds.

```bash
export ANDON_SANDBOX_DOCKER_SOCKET="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
docker --host "unix://$ANDON_SANDBOX_DOCKER_SOCKET" info
docker --host "unix://$ANDON_SANDBOX_DOCKER_SOCKET" build -t andon-sandbox:local sandbox
export ANDON_SANDBOX_BACKEND=rootless-docker
export ANDON_SANDBOX_IMAGE=andon-sandbox:local
```

Set these in the ignored `.env`, using real values from your account on the
configuration machine. The CLI does not pull sandbox images during inspection.

```dotenv
FIREWORKS_API_KEY=<your Fireworks key>
FIREWORKS_SWARM_MODEL=<Ultra-fast Fireworks deployment ID>
FIREWORKS_JUDGE_MODEL=<Fireworks judge deployment ID>
FIREWORKS_SLOW_MODEL=<comparable standard Fireworks deployment ID>
FIREWORKS_BASE_URL=https://api.fireworks.ai/inference/v1
```

The following opt-in commands can incur inference charges. The one-candidate
smoke uses a disposable order-charge checkout. Exit 1 means the candidate
survived and is equally valid evidence that the live path ran. Exit 4 means
inspect the unverified receipt and fix its reported issue before scaling up.

```bash
ANDON_INFERENCE_MODE=live ANDON_POPULATION=1 ANDON_GENERATIONS=1 \
  ANDON_GEN_DEADLINE_MS=20000 ANDON_TEST_TIMEOUT_S=15 \
  uv run python scripts/live_smoke.py --allow-live
```

Run each command separately. Keep the checkout, task intent, population, and
test environment constant for the comparison. The configured swarm model
selects Ultra-fast and `--no-ultra` selects the standard generator model.
Both use the same configured judge. Allow a wider development deadline until
the actual runtime is measured.

```bash
ANDON_INFERENCE_MODE=live ANDON_POPULATION=40 ANDON_GENERATIONS=3 \
  ANDON_GEN_DEADLINE_MS=60000 ANDON_TEST_TIMEOUT_S=15 \
  uv run andon run --repo demo/checkout --base demo-base \
  --task "Verify integer-cent partial refund boundaries"

ANDON_INFERENCE_MODE=live ANDON_POPULATION=40 ANDON_GENERATIONS=3 \
  ANDON_GEN_DEADLINE_MS=60000 ANDON_TEST_TIMEOUT_S=15 \
  uv run andon run --repo demo/checkout --base demo-base --no-ultra \
  --task "Verify integer-cent partial refund boundaries"
```

Receipts are under `.andon/receipts` by default. Review the selected `run_id`s
in the dashboard comparison view. Optional `ANDON_PRICE_IN_PER_M` and
`ANDON_PRICE_OUT_PER_M` supply estimated USD rates when usage is available.
Confirm billed usage separately in the provider dashboard.

## Phase 2 worker and review records

- Rootless executor, Codex `gpt-6.2-sol`, worker commit
  `a3449f5bf3111df27bed790f652261bc60364de6`, integrated as `8159c1f`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3Ab3fd77a3-d743-458b-8bed-be3113c74f08%3Adelegate-task%3Ae2adc102-d6c9-4ccf-b117-aa8442c28e01>
- Mixed diff, Codex `gpt-6.1-terra`, worker commit
  `dd1b682b5d910abfe08fe23031a8786e38841d9a`, integrated as `3c4fad0`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3Ab3fd77a3-d743-458b-8bed-be3113c74f08%3Adelegate-task%3A53dca8b7-71bd-4619-9d6b-9479fc23475b>
- T3 rejected the additional Antigravity dashboard task after the preceding
  run settled. The manager ran frontend checks and replayed every saved log.
- Independent review, Codex `gpt-6.1-sol`, clean branch
  `t3/review-rootless-executor` at
  `ade3d09b1668cddcbfca8dde32f6e0fa85432b8c`. The reviewer inspected the
  rootless controls, snapshot checks, incomplete generations and scope
  handling, with no confirmed P0/P1 finding. A real rootless daemon and
  authorized Fireworks account remain necessary for runtime verification.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3Ab3fd77a3-d743-458b-8bed-be3113c74f08%3Adelegate-task%3A2fcb30c2-b912-4a1c-ad63-9bb82c0cfc42>

## Phase 1 reference

The remainder records the initial milestone at `4a72848`.

## Executive summary

The local integration branch is `andon/overnight`. It contains a Python
inspection CLI, reviewed-fixture execution, an adaptive swarm, a Claude Code
Stop-hook example, JSONL receipts and events, a FastAPI event server, and a
React dashboard. The checkout demonstration and its generated recordings are
verified through the stop, test-only rework, and passing reinspection. The
weak tests missed seven of thirteen evaluated mutations. The revised suite killed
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

Install the dependencies from the repository root on Linux with Python 3.11+
and a supported Node release such as 22.12 or 24.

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

The manager verified 33 Python tests on Python 3.11 and 3.14, 22 checkout and rework tests, and 12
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
| `mock-stopped.jsonl` | Cord | 13 | 6 | 7 | 1.723 s | 0.715 s |
| `mock-shipped.jsonl` | Pass | 14 | 14 | 0 | 1.922 s | 0.785 s |
| `mock-comparison.jsonl` | Pass | 14 | 14 | 0 | 1.583 s | 0.319 s |

Peak observed test concurrency was 4. On the stopped recording, diff
processing took 9 ms, baseline coverage took 434 ms, and generation
orchestration took 1276 ms. Across concurrent mutant workers, snapshot copying
totaled 119 ms, Python process startup 18 ms, and selected pytest execution
3,303 ms. Validation totaled 9 ms and event writes 73 ms. Worker measurements
overlap. Test execution accounted for more local work than copying or startup.
The temporary workspaces reuse the installed environment. Each recording attempted
17 reviewed mutations across three waves.

The host denies unprivileged namespaces and has no bubblewrap. The fallback
executes only a reviewed fixture tree whose complete runnable content matches
an approved SHA-256 digest. The live Fireworks path can rank reviewed
business-logic candidates, judge equivalence and write rework text. The mock
demo uses the same local test infrastructure. Real Fireworks requests, Nexus
telemetry and Ultra-fast speed measurements remain pending. General-purpose
model-generated mutation execution remains outside the implemented scope.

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
  `6951aff7ec2b48fd2ed36306db18be9f8cdaaa30` in a Codex `gpt-6.1-terra` worktree
  on `t3/review-andon-commit`.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3Ab3fd77a3-d743-458b-8bed-be3113c74f08%3Adelegate-task%3Aa0ce7e30-da69-4d58-99a3-4bc48fc449b6>
  The reviewer reproduced the demo's ignored output environment setting and
  identified two static false-pass risks involving unmutated statements and
  deleted lines. All three were addressed in `008e14b`, with regression tests.
- Follow-up source and recording commit
  `e1d3ca67b83428ed56e095cf899c33f4453b6848` is the latest independently
  reviewed application commit. Codex `gpt-6.1-terra` verified the exact SHA on
  `t3/review-andon-scope-fixes` and passed nine focused tests. It confirmed no
  P0 or P1 release blocker in that review. One static limitation remains.
  A mixed replacement hunk with equal or greater new line count can hide
  individual deleted lines from the deletion report.
  <t3-thread://v2/214ef463-8ab8-4ced-aae2-db0dbf63011f/thread:delegated-task:command%3Amcp%3Ab3fd77a3-d743-458b-8bed-be3113c74f08%3Adelegate-task%3Ae1468479-4631-40b0-a6c2-cb95a1d68bf1>

## Morning priorities

1. Configure Fireworks and verify live requests with your authorized deployments.
2. Configure Nexus and connect the Claude Code project Stop hook.
3. Verify stronger execution isolation before inspecting checkout variants beyond the reviewed fixtures.
4. Measure live Ultra-fast latency, cost and open-model usage from actual provider data.
5. Rehearse the showcase and record the dashboard with live service data when available.
