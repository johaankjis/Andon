# Andon

**Quality inspection for software factories.**

Software factories turned off the lights: coding agents now write, test and ship code faster than any human can review it. A green test suite only proves the tests passed, not that they would catch a real bug. Andon is the inspection that works in the dark.

When your coding agent says it is done, Andon releases a swarm of fast open models that try to break the change with realistic bugs: an off by one in refund math, a skipped auth check, a timezone flip. The swarm learns where your tests are weak and piles onto those lines. Any bug the tests miss pulls the andon cord. The line stops, the survivors go back to the builder as rework orders, and the change ships only when the tests catch everything.

## How it works

```
spec ──▶ ASSEMBLY ──▶ INSPECTION ──▶ SHIP
         (Claude via    (Andon swarm on     ▲
          Nexus)         Fireworks          │
            ▲            Ultra-fast)        │
            │                │              │
            └── rework ◀── CORD PULLED      │
                orders     (survivors) ─────┘ after 2 rounds: escalate to a human
```

* **Frontier model builds, open swarm inspects.** Two different systems, so they do not share blind spots.
* **A real swarm.** Attackers share a scent board, survivors breed harder bugs, and specialist attack styles emerge from results.
* **Fast enough to sit inside the agent's turn.** Several generations of 40 attacks run in seconds on Ultra-fast.
* **Proof of done.** Every inspected change gets a receipt: attacks, survivors, seconds, cost.

## Quick start

```bash
cp .env.example .env          # add FIREWORKS_API_KEY and model ids
uv sync
uv run andon run --repo demo/checkout --base HEAD~1
uv run andon serve & (cd dashboard && npm i && npm run dev)
```

## Docs

| File | What it covers |
|---|---|
| `AGENTS.md` | Rules for every coding agent working on this repo |
| `docs/PRODUCT.md` | Problem, user, pitch, judging fit |
| `docs/ARCHITECTURE.md` | Modules, data flow, contracts |
| `docs/SWARM.md` | Scent board, breeding, specialists |
| `docs/PROMPTS.md` | Model prompts and JSON contracts |
| `docs/INTEGRATIONS.md` | Fireworks API, Nexus, agent hooks |
| `docs/DASHBOARD.md` | Factory floor UI |
| `docs/DEMO.md` | Demo repo, script, video plan |
| `docs/TASKS.md` | Build plan and agent assignments |
| `docs/DECISIONS.md` | Decision log |

Built for the Fireworks Ultra-fast Buildathon, December 2026.
