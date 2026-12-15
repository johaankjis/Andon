# Dashboard: the factory floor

Vite + React + TypeScript + Tailwind in `dashboard/`. Reads the SSE stream from `GET http://localhost:8787/events/stream` (all event types in `ARCHITECTURE.md`). It must also work against `andon replay fixtures/events/demo_run.jsonl` so it can be built before the engine exists and used as a recorded backup in the video.

## Look

Dark industrial: near black background, one safety amber accent for the cord, green for shipped, red for stopped line. Monospace for code and numbers. It should read clearly at 1080p in a screen recording, so no text smaller than 14 px.

## Layout (single screen, no routing)

```
┌───────────────────────────────────────────────────────────────┐
│ ANDON   line status: RUNNING / STOPPED / SHIPPED   ultra: ON  │  top bar, whole bar turns red on cord.pulled
├───────────────────────────────────────────────────────────────┤
│ INTAKE ─▶ ASSEMBLY ─▶ INSPECTION ─▶ REWORK ─▶ SHIPPED         │  factory line, ticket cards move on ticket.stage
├──────────────────────────────┬────────────────────────────────┤
│ SCENT MAP                    │ SWARM                          │
│ the diff with a heat overlay │ generation counter, live dots  │
│ per line from scent.updated  │ per attack: grey proposed,     │
│ survivors pulse amber        │ green killed, amber survived,  │
│                              │ dim rejected                   │
│                              │ specialist weights bar chart   │
├──────────────────────────────┴────────────────────────────────┤
│ REWORK ORDERS (from rework.sent)     │ RECEIPT / METRICS       │
│ numbered, plain language             │ yield, caught, escape,  │
│                                      │ seconds, cost, open %   │
└───────────────────────────────────────────────────────────────┘
```

## Key moments to make obvious

1. **Swarming:** across generations the heat concentrates on the weak lines. Animate scent changes over about 300 ms.
2. **Cord pull:** on `cord.pulled` the top bar turns red, the ticket jumps to REWORK, and a short alarm sound plays (muted toggle in the corner).
3. **Ship:** on `run.finished` with verdict pass, the ticket slides to SHIPPED and the receipt card appears.
4. **Side by side mode:** `?compare=1` shows two runs (Ultra-fast vs normal) stacked with elapsed timers, driven by two `run_id`s.

## Data handling

* Keep a reducer keyed by `run_id`; events arrive in `seq` order but the UI must tolerate gaps.
* No backend calls other than the SSE stream and `GET /runs/{id}` for the diff text.
