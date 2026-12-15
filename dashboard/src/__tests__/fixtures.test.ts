import { describe, expect, it } from "vitest";
import demoRunJsonl from "../../public/fixtures/demo_run.jsonl?raw";
import {
  FIXTURE_SCENARIOS,
  parseJsonlEvents,
  serializeFixtureToJsonl,
} from "../fixtures/demoFixtures";
import {
  createInitialDashboardState,
  dashboardReducer,
  formatHonestCost,
  formatHonestOpenShare,
  isValidEventEnvelope,
  selectLineStatus,
} from "../state/reducer";

describe("Frontend fixtures", () => {
  it("validates every bundled scenario against EventEnvelope and abstains from simulated cost/token claims", () => {
    for (const scenario of Object.values(FIXTURE_SCENARIOS)) {
      expect(scenario.events.length).toBeGreaterThan(0);

      for (const ev of scenario.events) {
        expect(isValidEventEnvelope(ev)).toBe(true);

        if (ev.type === "run.started" || ev.type === "run.finished") {
          expect(ev.data.inference_mode).toBe("mock");
        }
        if (ev.type === "run.finished" && ev.data.metrics) {
          const metrics = ev.data.metrics as Record<string, unknown>;
          expect(metrics.cost_usd).toBeNull();
          expect(metrics.open_model_share).toBeNull();
          expect(metrics.prompt_tokens).toBeNull();
          expect(metrics.completion_tokens).toBeNull();
        }
      }

      const state = dashboardReducer(createInitialDashboardState(), {
        type: "EVENTS_BATCH_RECEIVED",
        events: scenario.events,
        source: "fixture",
      });

      for (const runId of state.runOrder) {
        const run = state.runsById[runId];
        expect(formatHonestCost(run).measured).toBe(false);
        expect(formatHonestCost(run).value).toBe("N/A");
        expect(formatHonestOpenShare(run).measured).toBe(false);
        expect(formatHonestOpenShare(run).value).toBe("N/A");
      }
    }
  });

  it("concentrates scent on refund cap lines during cord_round and ships clean on ship_round", () => {
    const cordState = dashboardReducer(createInitialDashboardState(), {
      type: "EVENTS_BATCH_RECEIVED",
      events: FIXTURE_SCENARIOS.cord_round.events,
      source: "fixture",
    });
    const cordRun = cordState.runsById["r_fix_01_cord"];
    expect(selectLineStatus(cordRun)).toBe("STOPPED");
    expect(cordRun.reworkOrders).toHaveLength(3);
    expect(cordRun.scentByLine["checkout/refunds.py:41"]).toBeGreaterThan(
      cordRun.scentByLine["checkout/refunds.py:36"],
    );

    const shipState = dashboardReducer(createInitialDashboardState(), {
      type: "EVENTS_BATCH_RECEIVED",
      events: FIXTURE_SCENARIOS.ship_round.events,
      source: "fixture",
    });
    const shipRun = shipState.runsById["r_fix_02_ship"];
    expect(selectLineStatus(shipRun)).toBe("SHIPPED");
    expect(shipRun.survivorIds).toHaveLength(0);
  });

  it("keeps public/fixtures/demo_run.jsonl synchronized and valid", () => {
    const jsonl = serializeFixtureToJsonl(FIXTURE_SCENARIOS.full_loop.events);
    const parsedFromStatic = parseJsonlEvents(demoRunJsonl);
    expect(parsedFromStatic).toHaveLength(
      FIXTURE_SCENARIOS.full_loop.events.length,
    );
    expect(demoRunJsonl).toBe(jsonl);
  });
});
