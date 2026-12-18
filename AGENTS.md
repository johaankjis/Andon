# AGENTS.md

This is the shared instruction file for every coding agent working in this repo: Claude Code, Codex, OpenCode, Antigravity and anything else. Tool specific files (CLAUDE.md, GEMINI.md) only point back here. If something here conflicts with a tool specific file, this file wins.

## What we are building

**Andon** is the quality inspection station for software factories. When a coding agent says a change is done, Andon releases a swarm of fast open models (Fireworks Ultra-fast) that try to slip realistic bugs into the change. Every bug the test suite misses pulls the andon cord: the line stops, the surviving bugs go back to the builder agent as rework orders, and the change only ships once the tests catch everything.

Read these before writing code, in this order:

1. `docs/PRODUCT.md` for what and why
2. `docs/ARCHITECTURE.md` for modules, data flow and the event schema
3. `docs/SWARM.md` for the swarm algorithm (scent board, breeding, specialists)
4. `docs/PROMPTS.md` for every model prompt and its JSON contract
5. `docs/INTEGRATIONS.md` for Fireworks, Nexus and agent hooks
6. `docs/TASKS.md` to find your assigned task

## Hackathon rules that affect code

This is an entry for the Fireworks Ultra-fast Buildathon (Dec 14 to 20, 2026, submissions due Sun Dec 20 at 11:59 PM Eastern, which is Mon Dec 21 04:59 UTC). Judging weighs **how well the project uses Fireworks Nexus** first. So:

* Build this project through Nexus (`nexus auto` in Claude Code, Codex or OpenCode). Do not route build sessions through other providers if you can avoid it, because only Nexus usage shows up on the Nexus dashboard we demo.
* The swarm calls Fireworks hosted open models directly through the Fireworks API. Model ids come from env vars, never hardcode them.
* The project must be new code written during build week. Do not paste in old projects.

## Ground rules for agents

* **Stay inside your task.** Each task in `docs/TASKS.md` lists the files it owns. Do not edit files owned by another open task. If you need a change elsewhere, write it under "Requests" at the bottom of your task in `docs/TASKS.md`.
* **Contracts are frozen.** The event schema, mutant schema and CLI commands in `docs/ARCHITECTURE.md` are shared contracts. Changing one requires an entry in `docs/DECISIONS.md` first.
* **Small commits.** One logical change per commit, message format `area: what changed` (for example `swarm: add pheromone evaporation`).
* **Tests ship with code.** Every module in `andon/` gets tests in `tests/`. Model calls are mocked in tests; never call the real API from `pytest`.
* **No secrets in git.** Keys live in `.env` (gitignored). Use `.env.example` to document new variables.
* **Speed is the product.** Anything on the gate path must be async or parallel. If you add a step that takes more than a second, say so in your PR description.
* **Update status.** When you finish, tick your task's checkboxes in `docs/TASKS.md` and add a one line note.

## Stack

* Python 3.11+, `uv` for env and deps
* `httpx` (async) for Fireworks calls, `pydantic` v2 for every schema
* `typer` for the CLI, `fastapi` + `sse-starlette` for the event server
* `pytest` + `pytest-cov` (coverage contexts) for the demo target and our own tests
* Dashboard: Vite + React + TypeScript + Tailwind in `dashboard/`
* Lint and format: `ruff` for Python, `prettier` for the dashboard

## Commands

```bash
uv sync                       # install
uv run pytest                 # our tests (mocked models)
uv run andon run --repo demo/checkout --base HEAD~1   # one inspection run
uv run andon gate             # andon cord check, used by agent hooks
uv run andon serve            # event server on :8787
cd dashboard && npm i && npm run dev                  # factory floor on :5173
```

## Definition of done for any task

1. Acceptance criteria in `docs/TASKS.md` all pass
2. `uv run pytest` green and `ruff check` clean
3. No new hardcoded model ids, keys or absolute paths
4. Task checkboxes ticked
