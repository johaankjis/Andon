import { describe, expect, it } from "vitest";
import {
  buildCodeRowsFromHunks,
  createInitialDashboardState,
  dashboardReducer,
  formatHonestCost,
  formatHonestOpenShare,
  parseUnifiedDiffToCodeRows,
  selectDefaultComparePair,
  selectLineStatus,
  selectMutantCounts,
  selectSessionYield,
} from "../state/reducer";
import { EventEnvelope } from "../types";

describe("dashboardReducer", () => {
  it("processes all 14 event types across cord pull and pass runs keyed by run_id", () => {
    let state = createInitialDashboardState();

    const cordEvents: EventEnvelope[] = [
      {
        ts: "2026-12-15T05:00:00.000Z",
        run_id: "r_cord_1",
        seq: 1,
        type: "run.started",
        data: {
          repo: "demo/checkout",
          base: "HEAD~1",
          task: "Add partial refunds",
          ultra: true,
          inference_mode: "mock",
          ticket_id: "T-10",
          changed_lines: 4,
          hunks: [
            {
              file: "checkout/refunds.py",
              start: 40,
              end: 43,
              text: "    remaining = order.total - order.refunded\n    if amount > remaining:\n        raise ValueError('over cap')\n    order.refunded += amount\n",
            },
          ],
        },
      },
      {
        ts: "2026-12-15T05:00:00.100Z",
        run_id: "r_cord_1",
        seq: 2,
        type: "ticket.stage",
        data: { ticket_id: "T-10", stage: "inspection" },
      },
      {
        ts: "2026-12-15T05:00:00.200Z",
        run_id: "r_cord_1",
        seq: 3,
        type: "gen.started",
        data: {
          generation: 1,
          population: 3,
          target_lines: ["checkout/refunds.py:41"],
        },
      },
      {
        ts: "2026-12-15T05:00:00.300Z",
        run_id: "r_cord_1",
        seq: 4,
        type: "mutant.proposed",
        data: {
          id: "m_1",
          generation: 1,
          parent_ids: [],
          style: "boundary",
          file: "checkout/refunds.py",
          line_start: 41,
          line_end: 41,
          original: "    if amount > remaining:\n",
          replacement: "    if amount >= remaining:\n",
          rationale: "Blocks exact remaining balance refund",
          status: "proposed",
          killed_by: [],
          latency_ms: 110,
        },
      },
      {
        ts: "2026-12-15T05:00:00.350Z",
        run_id: "r_cord_1",
        seq: 5,
        type: "mutant.proposed",
        data: {
          id: "m_2",
          generation: 1,
          parent_ids: [],
          style: "logic",
          file: "checkout/refunds.py",
          line_start: 40,
          line_end: 40,
          original: "    remaining = order.total - order.refunded\n",
          replacement: "    remaining = order.total + order.refunded\n",
          rationale: "Adds refunded amount",
          status: "proposed",
          killed_by: [],
          latency_ms: 105,
        },
      },
      {
        ts: "2026-12-15T05:00:00.380Z",
        run_id: "r_cord_1",
        seq: 6,
        type: "mutant.proposed",
        data: {
          id: "m_3",
          generation: 1,
          parent_ids: [],
          style: "null",
          file: "checkout/refunds.py",
          line_start: 43,
          line_end: 43,
          original: "    order.refunded += amount\n",
          replacement: "    order.refunded += int(amount)\n",
          rationale: "Equivalent int cast",
          status: "proposed",
          killed_by: [],
          latency_ms: 90,
        },
      },
      {
        ts: "2026-12-15T05:00:00.450Z",
        run_id: "r_cord_1",
        seq: 7,
        type: "mutant.rejected",
        data: { id: "m_3", reason: "equivalent" },
      },
      {
        ts: "2026-12-15T05:00:00.500Z",
        run_id: "r_cord_1",
        seq: 8,
        type: "mutant.killed",
        data: {
          id: "m_2",
          killed_by: ["tests/test_refunds.py::test_full_refund"],
          test_ms: 84,
        },
      },
      {
        ts: "2026-12-15T05:00:00.550Z",
        run_id: "r_cord_1",
        seq: 9,
        type: "mutant.survived",
        data: { id: "m_1", test_ms: 91 },
      },
      {
        ts: "2026-12-15T05:00:00.600Z",
        run_id: "r_cord_1",
        seq: 10,
        type: "scent.updated",
        data: {
          lines: {
            "checkout/refunds.py:40": 0.05,
            "checkout/refunds.py:41": 1.05,
          },
        },
      },
      {
        ts: "2026-12-15T05:00:00.650Z",
        run_id: "r_cord_1",
        seq: 11,
        type: "specialists.updated",
        data: {
          weights: {
            boundary: 0.4,
            logic: 0.1,
            arithmetic: 0.1,
            state: 0.1,
            guard: 0.1,
            time: 0.1,
            null: 0.1,
          },
        },
      },
      {
        ts: "2026-12-15T05:00:00.700Z",
        run_id: "r_cord_1",
        seq: 12,
        type: "gen.finished",
        data: {
          generation: 1,
          killed: 1,
          survived: 1,
          rejected: 1,
          wall_ms: 500,
        },
      },
      {
        ts: "2026-12-15T05:00:00.750Z",
        run_id: "r_cord_1",
        seq: 13,
        type: "cord.pulled",
        data: { survivor_ids: ["m_1"], round: 1 },
      },
      {
        ts: "2026-12-15T05:00:00.800Z",
        run_id: "r_cord_1",
        seq: 14,
        type: "rework.sent",
        data: {
          orders: [
            "Add a test refunding the exact remaining refundable amount.",
          ],
        },
      },
      {
        ts: "2026-12-15T05:00:00.850Z",
        run_id: "r_cord_1",
        seq: 15,
        type: "run.finished",
        data: {
          verdict: "cord",
          inference_mode: "mock",
          metrics: {
            attacks: 3,
            valid: 2,
            killed: 1,
            survived: 1,
            rejected: 1,
            wall_ms: 850,
            model_calls: 6,
            prompt_tokens: null,
            completion_tokens: null,
            cost_usd: null,
            open_model_share: null,
          },
        },
      },
      {
        ts: "2026-12-15T05:00:00.900Z",
        run_id: "r_cord_1",
        seq: 16,
        type: "receipt.ready",
        data: {
          path_md: ".andon/receipts/r_cord_1.md",
          path_json: ".andon/receipts/r_cord_1.json",
        },
      },
    ];

    state = dashboardReducer(state, {
      type: "EVENTS_BATCH_RECEIVED",
      events: cordEvents,
      source: "live",
    });

    const run = state.runsById["r_cord_1"];
    expect(run).toBeDefined();
    expect(run.codeRows).toHaveLength(4);
    expect(run.codeRows[1].key).toBe("checkout/refunds.py:41");
    expect(run.cordPulled).toBe(true);
    expect(run.stage).toBe("rework");
    expect(selectLineStatus(run)).toBe("STOPPED");
    expect(state.cordPullCounter).toBe(1);
    expect(run.reworkOrders).toEqual([
      "Add a test refunding the exact remaining refundable amount.",
    ]);
    expect(run.scentByLine["checkout/refunds.py:41"]).toBe(1.05);
    expect(run.specialistWeights.boundary).toBe(0.4);
    expect(run.receipt?.pathMd).toBe(".andon/receipts/r_cord_1.md");

    const counts = selectMutantCounts(run);
    expect(counts).toEqual({
      total: 3,
      proposed: 0,
      killed: 1,
      survived: 1,
      rejected: 1,
      valid: 2,
    });
  });

  it("tolerates seq gaps, duplicate seq deliveries, and out-of-order mutant outcomes", () => {
    let state = createInitialDashboardState();

    // Join mid-stream at seq 5 before run.started, with mutant.killed before mutant.proposed
    state = dashboardReducer(state, {
      type: "EVENT_RECEIVED",
      event: {
        ts: "2026-12-15T05:10:01.000Z",
        run_id: "r_gap",
        seq: 5,
        type: "mutant.killed",
        data: {
          id: "m_late",
          killed_by: ["tests/test_a.py::test_ok"],
          test_ms: 40,
        },
      },
    });

    expect(state.runsById["r_gap"].needsHydration).toBe(true);
    expect(state.runsById["r_gap"].mutantsById["m_late"].status).toBe("killed");

    // Duplicate seq 5 is ignored idempotently
    const beforeCount = state.runsById["r_gap"].eventCount;
    state = dashboardReducer(state, {
      type: "EVENT_RECEIVED",
      event: {
        ts: "2026-12-15T05:10:01.000Z",
        run_id: "r_gap",
        seq: 5,
        type: "mutant.killed",
        data: {
          id: "m_late",
          killed_by: ["tests/test_a.py::test_ok"],
          test_ms: 40,
        },
      },
    });
    expect(state.runsById["r_gap"].eventCount).toBe(beforeCount);

    // Gap jump to seq 10 + late mutant.proposed at seq 4 preserves terminal "killed" status
    state = dashboardReducer(state, {
      type: "EVENT_RECEIVED",
      event: {
        ts: "2026-12-15T05:10:00.800Z",
        run_id: "r_gap",
        seq: 4,
        type: "mutant.proposed",
        data: {
          id: "m_late",
          generation: 1,
          parent_ids: [],
          style: "guard",
          file: "checkout/orders.py",
          line_start: 10,
          line_end: 10,
          original: "    if qty <= 0:\n",
          replacement: "    if qty < 0:\n",
          rationale: "Zero qty",
          status: "proposed",
          killed_by: [],
          latency_ms: 88,
        },
      },
    });

    state = dashboardReducer(state, {
      type: "EVENT_RECEIVED",
      event: {
        ts: "2026-12-15T05:10:02.000Z",
        run_id: "r_gap",
        seq: 10,
        type: "run.finished",
        data: { verdict: "pass", inference_mode: "mock" },
      },
    });

    const run = state.runsById["r_gap"];
    expect(run.seqGapCount).toBe(4); // gap between 5 and 10
    expect(run.mutantsById["m_late"].status).toBe("killed");
    expect(run.mutantsById["m_late"].rationale).toBe("Zero qty");
    expect(selectLineStatus(run)).toBe("SHIPPED");
  });

  it("enforces strict honest cost and open-model-share formatting with zero simulated claims", () => {
    let state = createInitialDashboardState();

    // Mock run: even if a numeric cost_usd were accidentally supplied, mock mode never claims live USD
    state = dashboardReducer(state, {
      type: "EVENTS_BATCH_RECEIVED",
      source: "live",
      events: [
        {
          ts: "2026-12-15T05:00:00Z",
          run_id: "r_mock",
          seq: 1,
          type: "run.started",
          data: { inference_mode: "mock", ultra: true },
        },
        {
          ts: "2026-12-15T05:00:02Z",
          run_id: "r_mock",
          seq: 2,
          type: "run.finished",
          data: {
            verdict: "pass",
            inference_mode: "mock",
            metrics: {
              attacks: 10,
              valid: 10,
              killed: 10,
              survived: 0,
              rejected: 0,
              wall_ms: 1200,
              model_calls: 20,
              cost_usd: 0.05,
              open_model_share: 1.0,
            },
          },
        },
      ],
    });

    const mockRun = state.runsById["r_mock"];
    expect(formatHonestCost(mockRun)).toEqual({
      value: "N/A",
      detail: "mock inference (no live spend)",
      measured: false,
    });
    expect(formatHonestOpenShare(mockRun)).toEqual({
      value: "N/A",
      detail: "mock inference",
      measured: false,
    });

    // Live run with real measured Fireworks usage reports exact numbers
    state = dashboardReducer(state, {
      type: "EVENTS_BATCH_RECEIVED",
      source: "live",
      events: [
        {
          ts: "2026-12-15T05:05:00Z",
          run_id: "r_live",
          seq: 1,
          type: "run.started",
          data: { inference_mode: "live", ultra: false },
        },
        {
          ts: "2026-12-15T05:05:18Z",
          run_id: "r_live",
          seq: 2,
          type: "run.finished",
          data: {
            verdict: "pass",
            inference_mode: "live",
            metrics: {
              attacks: 40,
              valid: 36,
              killed: 36,
              survived: 0,
              rejected: 4,
              wall_ms: 18100,
              model_calls: 76,
              prompt_tokens: 24000,
              completion_tokens: 3200,
              cost_usd: 0.0048,
              open_model_share: 0.945,
            },
          },
        },
      ],
    });

    const liveRun = state.runsById["r_live"];
    expect(formatHonestCost(liveRun)).toEqual({
      value: "$0.0048",
      detail: "live Fireworks usage",
      measured: true,
    });
    expect(formatHonestOpenShare(liveRun)).toEqual({
      value: "94.5%",
      detail: "live open-model calls",
      measured: true,
    });

    // Default compare pair automatically selects ultra=true vs ultra=false
    expect(selectDefaultComparePair(state.runOrder, state.runsById)).toEqual([
      "r_mock",
      "r_live",
    ]);
  });

  it("handles unverified and escalate verdicts and excludes unverified from clean yield", () => {
    let state = createInitialDashboardState();
    state = dashboardReducer(state, {
      type: "EVENTS_BATCH_RECEIVED",
      events: [
        {
          ts: "2026-12-15T05:00:00Z",
          run_id: "r_unv",
          seq: 1,
          type: "run.finished",
          data: {
            verdict: "unverified",
            inference_mode: "mock",
            uncovered: ["checkout/refunds.py:49"],
            message: "Uncovered changed line",
          },
        },
        {
          ts: "2026-12-15T05:01:00Z",
          run_id: "r_esc",
          seq: 1,
          type: "run.finished",
          data: {
            verdict: "escalate",
            inference_mode: "mock",
            round: 2,
          },
        },
      ],
    });

    expect(selectLineStatus(state.runsById["r_unv"])).toBe("UNVERIFIED");
    expect(selectLineStatus(state.runsById["r_esc"])).toBe("ESCALATED");

    const yieldInfo = selectSessionYield(state);
    expect(yieldInfo.evaluatedRuns).toBe(1); // unverified excluded
    expect(yieldInfo.passedRuns).toBe(0);
  });

  it("hydrates GET /runs/{id} code rows from hunks and unified diffs", () => {
    const hunksRows = buildCodeRowsFromHunks([
      {
        file: "checkout/discounts.py",
        start: 10,
        end: 11,
        text: "def clamp(x):\n    return max(0, x)\n",
      },
    ]);
    expect(hunksRows.map((r) => r.key)).toEqual([
      "checkout/discounts.py:10",
      "checkout/discounts.py:11",
    ]);

    const diffRows = parseUnifiedDiffToCodeRows(
      [
        "--- a/checkout/orders.py",
        "+++ b/checkout/orders.py",
        "@@ -20,2 +20,3 @@",
        " def total(items):",
        "+    if not items: return 0",
        "     return sum(items)",
      ].join("\n"),
    );
    expect(diffRows.map((r) => r.key)).toEqual([
      "checkout/orders.py:20",
      "checkout/orders.py:21",
      "checkout/orders.py:22",
    ]);

    let state = createInitialDashboardState();
    state = dashboardReducer(state, {
      type: "HYDRATE_RUNS_LIST",
      runs: [
        {
          run_id: "r_hist_1",
          verdict: "pass",
          inference_mode: "mock",
          ultra: true,
        },
      ],
    });
    expect(state.runsById["r_hist_1"].needsHydration).toBe(true);

    state = dashboardReducer(state, {
      type: "HYDRATE_RUN_DETAIL",
      runId: "r_hist_1",
      detail: {
        run_id: "r_hist_1",
        events: [
          {
            ts: "2026-12-15T05:00:00Z",
            run_id: "r_hist_1",
            seq: 1,
            type: "run.started",
            data: {
              repo: "demo/checkout",
              inference_mode: "mock",
              hunks: [
                {
                  file: "checkout/refunds.py",
                  start: 1,
                  end: 2,
                  text: "from .orders import Order\n\n",
                },
              ],
            },
          },
        ],
      },
    });

    expect(state.runsById["r_hist_1"].needsHydration).toBe(false);
    expect(state.runsById["r_hist_1"].codeRows).toHaveLength(2);
  });
});
