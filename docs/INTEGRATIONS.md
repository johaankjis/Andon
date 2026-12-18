# Integrations

## Fireworks API (swarm runtime)

* OpenAI compatible endpoint: `POST {FIREWORKS_BASE_URL}/chat/completions` with `Authorization: Bearer {FIREWORKS_API_KEY}`. Default base URL `https://api.fireworks.ai/inference/v1`.
* Model ids come from env: `FIREWORKS_SWARM_MODEL`, `FIREWORKS_JUDGE_MODEL`, and `FIREWORKS_SLOW_MODEL` (the same model without Ultra-fast, used by `--no-ultra` for the side by side demo). Pick Ultra-fast enabled models in the Fireworks console once the account has access; do not hardcode ids.
* Send JSON schemas for mutation generation and rework. Send JSON object mode for equivalence. Validate every response locally with Pydantic.
* Set `FIREWORKS_GENERATION_REASONING_EFFORT=low` for the tested Nexus Auto generation setting. Keep judge effort at the provider default or explicitly set `FIREWORKS_JUDGE_REASONING_EFFORT=medium` or `high` on a compatible deployment. Requests that reject the setting are not resent without it.
* Track `usage.prompt_tokens` and `usage.completion_tokens` from every response. Cost = tokens x per million prices from env (`ANDON_PRICE_IN_PER_M`, `ANDON_PRICE_OUT_PER_M`). Record latency per call.
* One shared `httpx.AsyncClient` with HTTP/2 and connection pooling; semaphore from `ANDON_MAX_INFLIGHT`.
* Retries: one retry on 429 or 5xx with 200 ms jitter, then drop the call. Never block the generation on a straggler: each generation has a deadline (`ANDON_GEN_DEADLINE_MS`, default 6000) after which outstanding calls are cancelled.

## Getting Ultra-fast access (human task)

Ultra-fast is unlocked through the daily buildathon challenges (posted 17:00 UTC Dec 15 to 19, submit by 23:00 UTC, access turns on the next day). Do the first one immediately. Until access lands, develop against a normal fast model; the code path is identical.

## Fireworks Nexus (building the project)

* Every agent session that builds this repo should run through Nexus (`nexus auto`) inside Claude Code, Codex or OpenCode, so usage lands on the Nexus dashboard.
* Screenshot the Nexus dashboard (spend by model, open model share) on Saturday for the demo video.
* Antigravity and OpenRouter models through OpenCode do not count as Nexus usage. Use them for side work only.

## Claude Code Stop hook (the andon cord)

Installed in task T6. `.claude/settings.json`:

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          { "type": "command", "command": "uv run andon gate --hook claude", "timeout": 120 }
        ]
      }
    ]
  }
}
```

Behaviour of `andon gate --hook claude`:

* Reads the hook JSON from stdin. If `stop_hook_active` is true and the stored rework round is already at `ANDON_MAX_ROUNDS`, exit 0 after writing an escalation note, so the hook can never loop forever.
* If there is no diff against `HEAD`, exit 0 immediately.
* On pass: exit 0, write the receipt path to stdout.
* On cord: exit 2 and print the rework orders to stderr. Claude Code shows stderr to the model and keeps it working.
* On error: exit 0 with a warning on stderr. A broken inspector must never trap the agent.

Verify the exact hook input fields and exit code semantics against the current Claude Code hooks reference before shipping, since they can change between versions.

## Codex and OpenCode

No hook dependency. Both run `uv run andon gate` as the last step of a task, instructed via `AGENTS.md`, and treat a nonzero exit as rework. For the demo, Claude Code with the Stop hook is the primary path.

## Task intent

The gate looks for task intent in this order: `--task`, `.andon/task.md`, the last commit message, the PR title from `ANDON_TASK` env. Better intent means sharper attacks, so the demo always writes `.andon/task.md` at intake.

## Rootless live executor

From the same unprivileged Linux account that runs Andon, identify the local
rootless Docker socket. Rootless Docker must report cgroup v2 support for CPU,
memory, swap, and PID limits. The CLI must be available in `/usr/bin` or `/bin`.
Provision Docker and cgroup delegation using your host's supported setup. These
steps are a host administrator task on ZimaOS.

The following example assumes the conventional local rootless socket. Run the
image build only after you have authorized network access for provisioning.

```bash
export ANDON_SANDBOX_DOCKER_SOCKET="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
docker --host "unix://$ANDON_SANDBOX_DOCKER_SOCKET" info
docker --host "unix://$ANDON_SANDBOX_DOCKER_SOCKET" build -t andon-sandbox:local sandbox
export ANDON_SANDBOX_BACKEND=rootless-docker
export ANDON_SANDBOX_IMAGE=andon-sandbox:local
```

The executor resolves the image locally and launches with `--pull=never`.
For a different Python target, preinstall its test dependencies in a trusted
image. Project tests run in a read-only copy with a bounded temporary directory
and no network access. The original working tree and host socket are outside
the test container. A dirty or unavailable executor leaves the gate unverified.

## Live checkout demo on the local runner

Set `ANDON_SANDBOX_BACKEND=reviewed-demo` with live inference to run
the built-in checkout on the existing bounded subprocess runner.
Full snapshot digests are compiled into the application. User-supplied
mock fixture hashes have no effect on live admission. The executor
validates AST edits before creating a mutated copy. The local runner
requires `prlimit` and trusts the reviewed fixture and tests.
See the Fireworks activation section of `MORNING_HANDOFF.md` for the
opt-in single-mutation command.
