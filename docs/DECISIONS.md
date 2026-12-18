# Decisions

Append only. Format: number, date, decision, why, consequences. Any change to a frozen contract in `ARCHITECTURE.md` needs an entry here first.

## D1, 2026-12-15: Python + pytest only for the hackathon
Why: fastest path to a working demo; coverage contexts give us line to test mapping for free.
Consequence: language agnostic design, Python only implementation.

## D2, 2026-12-15: LLM mutants instead of rule based operators
Why: intent aware bugs matter more than operator flips and produce far fewer meaningless mutants.
Consequence: needs a validity check and an equivalence judge; costs model calls, which is fine on cheap open models.

## D3, 2026-12-15: Builder and inspectors are different model families
Why: independent verification; the core software factory pitch.
Consequence: builder runs through Nexus on a frontier model, the swarm runs on Fireworks open models.

## D4, 2026-12-15: Rework orders describe gaps, never patches
Why: the builder must fix the tests, not apply our mutant; avoids leaking bugs into the codebase.

## D5, 2026-12-15: The gate fails open on internal errors
Why: a broken inspector must never trap an agent in a loop. Errors are loud on stderr and in the receipt.

## D6, 2026-12-15: Mock first, with explicit unverified verdicts

Mock inference is the local default and produces no live token or cost claims. Every
run identifies its inference mode in run metadata. Additive event data keys carry
mode, instrumentation and diagnostics while preserving the envelope and event names.
A red baseline, uncovered changed executable lines, empty evaluated population, or
infrastructure failures that compromise a clean result produce an unverified receipt.
The Claude hook fails open on inspector errors. Standalone inspection exits 4.

## D7, 2026-12-15: Reviewed business-logic mutations on this host

This host has no bubblewrap and denies unprivileged namespace creation. The local
demo uses reviewed deterministic checkout mutations. Scope the model path to
ordinary business-logic regressions, including refund arithmetic and boundaries.
Use a reviewed catalog for execution on hosts without stronger isolation. Arbitrary
model output cannot authorize a subprocess on those hosts. Live model experiments
and Nexus setup require the user's configured accounts.

## D8, 2026-12-15. Re-evaluate survivors after test rework

A later gate run loads the previous same-task receipt. A standalone run can
supply one via `ANDON_RECHECK_RECEIPT`. The swarm schedules matching reviewed
survivors even if their original parents would no longer survive. Rework
text remains deduplicated by changed range and specialist style. Receipts
retain every surviving mutation so the next run can test each one.

## D9, 2026-12-15. Report gaps in the evaluated scope

An inspection without survivors now requires an evaluated mutation affecting
each changed executable statement that pytest marks as in scope. Physical
continuation lines map to their statement anchor. Receipts show statements
without evaluated mutations. Deletions without a current-side counterpart
and shortened diff hunks require review. Either gap prevents a clean pass.

## D10, 2026-12-15. Bound generated edits and require isolated live execution

Live output consists of one or two changes to tokens already present in a
changed business-rule function. A narrow numeric and operator grammar prevents
generated statements, imports, calls and arbitrary text. Security-sensitive
scope stays outside generation. Exact source matching and full-file parsing
remain required. The isolated executor independently gates live pytest.

The live gate admits only a preloaded image on a local rootless Linux Docker
daemon with enforceable resource limits. It checks runtime readiness before
inference. Tests run on disposable, read-only snapshots with a private scratch
directory and an empty network. Live tests bypass the mock coverage cache.
The baseline and mutation runs must use matching snapshot digests.

Mixed diff hunks report old-side replacements and unpaired deletions. Pairing
is conservative and heuristic. Large ambiguous rewrites require review. The
event and receipt payloads carry additive replacement metadata.

## D11, 2026-12-18. Declarative live mutations for the reviewed demo

Live generation keeps its existing one- or two-token instruction contract.
A full-module AST comparison admits only changes to approved operators and
bounded integer or boolean constants at the original AST positions. The local
reviewed-demo backend verifies the built-in runnable snapshot digest before
baseline execution and rechecks it before each mutation. It also reconstructs
the patch from the scoped instructions and independently repeats AST validation
before launching the selected tests. The existing mock catalog and optional
rootless Docker backend remain available. AST validation is an edit policy.
The local runner relies on trust in the pinned checkout and its tests.

## D12, 2026-12-18. Capture the model served by Nexus Auto

Receipts and final events include additive counts by served model when
Fireworks provides the response model ID. Nexus Auto can be scoped to
Fireworks using the provider header supported by the official Nexus CLI.
The single-mutation verification disables transport retries.

## D13, 2026-12-18. Record per-request inference diagnostics

Receipts and run-completion events include response schema, served model,
finish reason, HTTP status, request latency, and available input, output,
and reasoning-token counts. This metadata excludes prompts, response text,
and credentials.

## D14, 2026-12-18. Bound and observe live swarm validation

An optional Fireworks request limit counts HTTP attempts across generation,
judgment, and rework. An optional live rework limit uses local orders for
the remaining survivors. Inference telemetry adds request start offsets.
Existing rejection events tag live duplicates in the detail field.

## D15, 2026-12-18. Use numbered mutation sites and a generation schema

The live generator chooses one or two numbered sites and supplies replacement
tokens. Local code resolves sites to their original line and token, checks
coverage and edit scope, renders the patch, and validates the full AST as before.
Comparison, arithmetic, boolean and bounded decimal choices come from the
existing allowlist. Previous receipts retain their original format.

Generation requests use Fireworks JSON Schema output and can optionally
set a generation-only reasoning effort. Transport and Pydantic validation
remain mandatory. Nexus Auto compatibility for the new schema is pending
an authorized live verification.

## D16, 2026-12-18. Record live validation stages and safe rejection diagnostics

Live generation events report separate schema, site and AST pass counts before
deduplication. Rejection events record the attempt ID, stage and machine-readable
category. Inference telemetry correlates generation, judge and rework calls with
the attempt ID and retains Pydantic error types and known schema paths. Raw
rejected output, arbitrary field names, provider error bodies and credentials
are excluded from these diagnostics. Verdict rules and AST checks are preserved.

## D17, 2026-12-18. Distinguish requested reasoning effort from observed usage

Receipts record the requested effort per call when configured. An HTTP
400 or 422 that identifies the reasoning parameter is reported as a
reasoning-effort rejection. The client does not resend without the option.
Generation can opt into low effort independently of equivalence judging,
which defaults to the provider's setting and can explicitly request medium
or high where supported. Requested effort is not evidence of a token cap.

## D18, 2026-12-18. Constrain live rework responses to the validated order schema

The live rework prompt requests exactly one plain-language order string and
includes a shape example. Chat Completions receives the existing Rework model
as a JSON Schema, including the extra-field prohibition. Local validation and
the deterministic fallback still apply. The low-effort live comparison was
completed before this change to keep the rework request comparable.

## D19, 2026-12-18. Verify live generation scheduling and duplicate lineage

Live generation start events include scheduled mutation IDs, styles, targets
and parent IDs. Duplicate rejection events link to the first mutation with
the same patched-source fingerprint. These additive fields make
cross-generation selection and deduplication verifiable from a replay.
Generation, hashing, validation and verdict behavior are preserved.

## D20, 2026-12-18. Ground rework orders in the validated edit

A recorded rationale described `>=` as allowing an over-refund when it rejects an
exact refund. Rework requests and the deterministic fallback now use the original
code, validated replacement and covering tests, and omit the rationale. Andon
derives the original result at equality for single-comparison `if` guards that
change between strict and inclusive, limited to the check being reached. Those
orders skip the model, whose text could contradict the derived answer. Other edits
get a model suggestion after the verified facts. Explanations never affect verdicts.

## D21, 2026-12-18. Submission claims follow recorded evidence

The live builder and swarm were both served through Nexus Auto by the same open model, so D3's goal of
different model families is not demonstrated. Public documents make no claim about
cost or about speed against a standard deployment.

## D22, 2026-12-18. Registration, deadline and license

The requested registration is the Startup track with Open + closed model selection,
subject to organizer approval. The official updated deadline is December 20, 2026 at
11:59 PM Eastern. The project is released under the MIT License.
