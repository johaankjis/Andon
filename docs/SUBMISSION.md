# Submission kit

Fireworks Ultra-fast Buildathon. Requested registration: **Startup track,
Open + closed model selection**, subject to organizer approval.
Submissions close Sunday, December 20, 2026 at 11:59 PM Eastern.

## Short description

> Andon is a quality gate for autonomous coding agents. When an agent says its work
> is done, a swarm of fast open models on Fireworks plants small, realistic bugs in
> the change and runs the real tests against each one. If a bug survives, Andon stops
> the line and tells the agent which behavior is untested. In a recorded live run it
> found a refund bug that every covering test missed in 3.7 seconds.

**Tagline:** Your agent's tests are green. Would they catch a bug?

## Architecture summary

1. Andon maps the changed lines to the tests that cover them.
2. Fireworks models, routed by Nexus Auto, choose edits from numbered sites. They
   never write code directly.
3. Andon checks each edit against the full syntax tree and drops duplicates. A
   second model call filters edits that change nothing.
4. Pytest runs the covering tests on a disposable copy. The tests decide the result.
5. Survivors steer the next generation through line scent, style weights and
   parentage.
6. Any survivor stops the change and produces a rework order. The next inspection
   tries the same bug again.

Python and asyncio run the gate, FastAPI streams events, and React shows the
factory floor. Every run leaves a replayable log and a receipt.

## Verified performance

Times are total inspection time. All five are live Fireworks runs.

| Run | Attempts | Valid | Caught / survived | Requests | Median generation request | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `r_4b9514fa96cc472b` | 1 | 1 | 0 / 1 | 3 | 1.13 s | 3.72 s |
| `r_4adf598175ac4442`, default effort | 10 | 7 | 2 / 3 | 16 | 1.54 s | 12.24 s |
| `r_256dcd519c76447d`, low effort | 10 | 10 | 4 / 4 | 19 | 1.76 s | 5.78 s |
| `r_76d510eaaef64b84`, low effort repeat | 10 | 10 | 3 / 4 | 18 | 1.74 s | 5.50 s |
| `r_310856fa789b4f47`, three generations | 30 | 28 | 3 / 6 | 41 | 1.49 s | 11.78 s |

| Rework step | Result |
| --- | --- |
| Claude Code on Nexus Auto adds the prepared tests | 1.81 s, two turns |
| Reinspection `r_d4bf323bbb934fad` | Passed in 0.72 s, no model calls |

Across these five runs, 89 of 97 requests were served by
`deepseek-v4p1-flash-1214-ultrafast`. The rest went to `glm-5p3` (7) and
`glm-5p3-flash` (1).

Not measured: cost, savings, and Ultra-fast against a standard deployment. Receipts
are in `fixtures/receipts/` and caveats are in the [README](../README.md#results).

## Capture Nexus usage privately

Do this in your own browser. Only you can see the account data.

1. Sign in to Fireworks with the account used for this build and open the Nexus
   usage view.
2. Set the dates to cover December 15 through today.
3. Capture total usage, usage by model, and the savings figure if one is shown.
   Include the date range in the picture.
4. Crop or cover your email, account name, keys, payment details and other projects.
5. Save the originals outside this repository. Add only a redacted copy.
6. Quote savings exactly as Nexus words them, including what they are compared
   against. Andon's receipts cannot confirm them.

Some build sessions used other providers, so do not say the whole project was built
through Nexus.

## Checklist

Ready:

- [x] README, architecture diagram and screenshots
- [x] Demo script, replays and mock backup
- [x] Receipts for every quoted number
- [x] Independent review of the exact application commit, `dc47d95`
- [x] MIT License
- [x] Finished branch and `demo-base` tag prepared for `main`
- [x] Secret and private path scan of tracked files and Git history

For you to do:

- [ ] Get organizer approval for Startup with Open + closed model selection, and check
      that the registration uses your Nexus email.
- [ ] Ask the organizers whether that selection needs a closed model in use. Every model
      recorded in the receipts is open.
- [ ] Capture the Nexus screenshots.
- [ ] Record the two-minute video from [DEMO.md](DEMO.md).
- [ ] Make the repository public, then test the README steps from a fresh clone.
- [ ] Submit the repository and video links before the deadline.
