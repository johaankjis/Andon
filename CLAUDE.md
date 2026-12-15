# CLAUDE.md

@AGENTS.md

## Claude Code specifics

* Run Claude Code through Nexus for every session on this repo so the work counts toward the Nexus judging criterion.
* Your default assignments are the swarm engine and the gate (see `docs/TASKS.md`, owner `claude`). Pick the lowest numbered open task you own.
* Use plan mode for any task touching `andon/swarm/` and write the plan into the task's notes before coding.
* The Stop hook in `.claude/settings.json` runs `andon gate` once the gate exists (task T6). Until then it is not installed. Read `docs/INTEGRATIONS.md` before touching hook config, and always respect `stop_hook_active` so the hook can never loop forever.
* When a hook blocks you with surviving mutants, treat each one as a rework order: write a test that fails on the mutant and passes on the real code. Do not weaken or delete existing tests to get green.
