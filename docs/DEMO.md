# Demo

The main story is one live bug, from stop to fix. The three-generation run then
shows how the swarm behaves. Both are replays of recorded live runs, so the demo
needs no account and spends nothing.

## Setup

```bash
uv sync --locked && npm --prefix dashboard ci
export ANDON_DATA_DIR=$(mktemp -d)
uv run andon serve                                    # terminal 1
npm --prefix dashboard run dev -- --host 127.0.0.1    # terminal 2
```

Open <http://127.0.0.1:5173> at 1920 by 1080. In terminal 3, set `ANDON_DATA_DIR`
to the same directory as terminal 1, then run each replay when the script calls
for it:

```bash
uv run andon replay fixtures/events/live-nexus-single-mutation.jsonl
uv run andon replay fixtures/events/live-builder-reinspection.jsonl
uv run andon replay fixtures/events/live-nexus-low-three-by-ten.jsonl
```

## Two-minute script

| Time | On screen | Say |
| --- | --- | --- |
| 0:00 | Empty factory floor | "Coding agents ship changes faster than anyone can read them. A green test suite only tells you the tests passed. It doesn't tell you they would catch a mistake." |
| 0:15 | Start the single-mutation replay | "This is a recorded live run. The change caps refunds at the remaining balance, and its tests are green. Andon asks Fireworks, through Nexus Auto, for one plausible bug." |
| 0:30 | Line 37 lights up and the cord pulls | "It changed 'greater than' to 'greater than or equal'. Now a customer can't refund their exact balance. Every test still passed, so Andon stops the line. That took 3.7 seconds and three model requests." |
| 0:45 | Rework order | "The builder gets an order describing the missing test." |
| 0:55 | `fixtures/receipts/builder-trial-summary.json`, then the reinspection replay | "Claude Code, running on Nexus Auto, adds the prepared regression tests in under two seconds. Andon runs the same bug again. This time it's caught, with no model calls, and the change ships." |
| 1:15 | Three-generation replay | "With a full swarm, survivors leave a scent on weak lines. In the second generation, eight of ten attacks targeted the two lines where bugs had survived." |
| 1:35 | Ancestry panel | "Survivors become parents. This one's child also survived. These three combined two parents, but the model ran out of output before they reached the tests, and Andon says so." |
| 1:50 | Nexus usage screenshot | "Models propose the bugs. Real tests decide. Andon is the inspection station for software factories." |

## Keep it accurate

- Say "recorded live run" for these replays. Say "mock" for `mock_demo.py`.
- The builder copied a prepared test file. Do not say it wrote the tests.
- Do not claim a speedup over standard inference, a cost, or a live crossover that
  reached the tests. None was measured.

## Backup

`uv run python scripts/mock_demo.py --serve` runs the complete stop, rework and ship
story with mock inference and real pytest runs.

## Recording checklist

- Record at 1080p with terminal text at 16 px or larger.
- Keep the "Recorded replay" label visible.
- Hide email addresses, account names and keys, including in browser tabs.
- Save a second full take.
