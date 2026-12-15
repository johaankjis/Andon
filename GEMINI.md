# GEMINI.md (Antigravity)

Read `AGENTS.md` first. It is the source of truth for this repo.

## Antigravity specifics

* Your default assignment is the factory floor dashboard in `dashboard/` (tasks owned by `antigravity` in `docs/TASKS.md`). Read `docs/DASHBOARD.md` and the event schema in `docs/ARCHITECTURE.md` before starting.
* Use the built in browser to check the dashboard against a replayed event log (`fixtures/events/demo_run.jsonl`) and attach a screenshot to your task notes.
* Do not edit anything under `andon/` or `demo/`. If the dashboard needs a new event field, add a request under your task in `docs/TASKS.md`.
* Note for the human running this: Antigravity sessions do not go through Nexus, so keep Antigravity on dashboard polish and let Nexus routed agents carry the core engine.
