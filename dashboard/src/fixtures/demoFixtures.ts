import { ATTACK_STYLES, EventEnvelope, Hunk, Mutant } from "../types";
import { isValidEventEnvelope } from "../state/reducer";

export type FixtureScenarioId =
  | "full_loop"
  | "cord_round"
  | "ship_round"
  | "compare_pair"
  | "unverified_guardrail";

export interface FixtureScenario {
  id: FixtureScenarioId;
  label: string;
  description: string;
  events: EventEnvelope[];
}

export const DEMO_REFUNDS_HUNKS: Hunk[] = [
  {
    file: "checkout/refunds.py",
    start: 35,
    end: 50,
    text: [
      "def partial_refund(order: Order, amount_cents: int) -> RefundReceipt:",
      "    if amount_cents <= 0:",
      '        raise ValueError("refund amount must be positive")',
      "    remaining_cents = order.total_cents - order.refunded_cents",
      "    if remaining_cents <= 0:",
      '        raise ValueError("order has no refundable balance")',
      "    if amount_cents > remaining_cents:",
      '        raise ValueError("refund exceeds remaining refundable balance")',
      "    order.refunded_cents += amount_cents",
      "    is_final = order.refunded_cents == order.total_cents",
      "    return RefundReceipt(",
      "        order_id=order.id,",
      "        amount_cents=amount_cents,",
      "        remaining_cents=order.total_cents - order.refunded_cents,",
      "        fully_refunded=is_final,",
      "    )",
    ].join("\n"),
  },
  {
    file: "checkout/discounts.py",
    start: 18,
    end: 25,
    text: [
      "def apply_fixed_discount(subtotal_cents: int, coupon_cents: int) -> int:",
      "    if coupon_cents < 0:",
      '        raise ValueError("coupon cannot be negative")',
      "    discounted = subtotal_cents - coupon_cents",
      "    if discounted < 0:",
      "        return 0",
      "    return discounted",
      "",
    ].join("\n"),
  },
];

function tsOffset(baseMs: number, offsetMs: number): string {
  return new Date(baseMs + offsetMs).toISOString();
}

function buildUniformScent(
  hunks: Hunk[],
  initial = 0.1,
): Record<string, number> {
  const map: Record<string, number> = {};
  for (const h of hunks) {
    for (let line = h.start; line <= h.end; line += 1) {
      map[`${h.file}:${line}`] = initial;
    }
  }
  return map;
}

function evolveScent(
  prev: Record<string, number>,
  survivorRanges: Array<{ file: string; start: number; end: number }>,
  evaporation = 0.5,
  deposit = 1.0,
): Record<string, number> {
  const next: Record<string, number> = {};
  for (const [k, v] of Object.entries(prev)) {
    next[k] = Number((v * evaporation).toFixed(4));
  }
  for (const r of survivorRanges) {
    for (let line = r.start; line <= r.end; line += 1) {
      const key = `${r.file}:${line}`;
      next[key] = Number(((next[key] ?? 0.05) + deposit).toFixed(4));
    }
  }
  return next;
}

function buildCordRoundEvents(
  runId = "r_fix_01_cord",
  baseIso = "2026-12-15T05:00:00.000Z",
  ultra = true,
  paceFactor = 1,
): EventEnvelope[] {
  const baseMs = Date.parse(baseIso);
  const events: EventEnvelope[] = [];
  let seq = 1;
  let t = 0;

  const push = (
    dtMs: number,
    type: EventEnvelope["type"],
    data: Record<string, unknown>,
  ) => {
    t += Math.round(dtMs * paceFactor);
    events.push({
      ts: tsOffset(baseMs, t),
      run_id: runId,
      seq: seq++,
      type,
      data,
    });
  };

  let scent = buildUniformScent(DEMO_REFUNDS_HUNKS, 0.1);

  push(0, "run.started", {
    repo: "demo/checkout",
    base: "demo-base",
    task: "Add partial refunds with a cap at the remaining refundable amount",
    ultra,
    inference_mode: "mock",
    ticket_id: "CHK-104",
    round: 1,
    changed_lines: 23,
    hunks: DEMO_REFUNDS_HUNKS,
  });

  push(80, "ticket.stage", { ticket_id: "CHK-104", stage: "intake" });
  push(140, "ticket.stage", { ticket_id: "CHK-104", stage: "assembly" });
  push(180, "ticket.stage", { ticket_id: "CHK-104", stage: "inspection" });
  push(60, "scent.updated", { lines: scent });

  // Generation 1: broad exploration across changed hunks
  push(90, "gen.started", {
    generation: 1,
    population: 12,
    target_lines: [
      "checkout/refunds.py:36",
      "checkout/refunds.py:41",
      "checkout/refunds.py:43",
      "checkout/discounts.py:22",
    ],
  });

  const gen1Mutants: Array<{
    mutant: Mutant;
    outcome: "killed" | "survived" | "invalid" | "equivalent";
    killedBy?: string[];
  }> = [
    {
      mutant: {
        id: `${runId}_m101`,
        generation: 1,
        parent_ids: [],
        style: "guard",
        file: "checkout/refunds.py",
        line_start: 36,
        line_end: 36,
        original: "    if amount_cents <= 0:\n",
        replacement: "    if amount_cents < 0:\n",
        rationale:
          "Permits zero-cent refund receipts to be created without raising ValueError",
        status: "proposed",
        killed_by: [],
        latency_ms: 110 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_refunds.py::test_zero_refund_rejected"],
    },
    {
      mutant: {
        id: `${runId}_m102`,
        generation: 1,
        parent_ids: [],
        style: "logic",
        file: "checkout/refunds.py",
        line_start: 39,
        line_end: 39,
        original: "    if remaining_cents <= 0:\n",
        replacement: "    if remaining_cents < 0:\n",
        rationale:
          "Skips depleted-balance guard when order is already refunded in full",
        status: "proposed",
        killed_by: [],
        latency_ms: 125 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_refunds.py::test_refund_after_full_refund_raises"],
    },
    {
      mutant: {
        id: `${runId}_m103`,
        generation: 1,
        parent_ids: [],
        style: "boundary",
        file: "checkout/refunds.py",
        line_start: 41,
        line_end: 42,
        original:
          '    if amount_cents > remaining_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        replacement:
          '    if amount_cents > remaining_cents + 1:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        rationale:
          "Off-by-one cent cap allows partial refund one cent above remaining balance",
        status: "proposed",
        killed_by: [],
        latency_ms: 132 * paceFactor,
      },
      outcome: "survived",
    },
    {
      mutant: {
        id: `${runId}_m104`,
        generation: 1,
        parent_ids: [],
        style: "null",
        file: "checkout/refunds.py",
        line_start: 44,
        line_end: 44,
        original: "    is_final = order.refunded_cents == order.total_cents\n",
        replacement:
          "    is_final = bool(order.refunded_cents == order.total_cents)\n",
        rationale: "Equivalent boolean wrap",
        status: "proposed",
        killed_by: [],
        latency_ms: 98 * paceFactor,
      },
      outcome: "equivalent",
    },
    {
      mutant: {
        id: `${runId}_m105`,
        generation: 1,
        parent_ids: [],
        style: "arithmetic",
        file: "checkout/discounts.py",
        line_start: 19,
        line_end: 19,
        original: "    if coupon_cents < 0:\n",
        replacement: "    if coupon_cents <= 0:\n",
        rationale: "Rejects zero-value promotional coupon codes",
        status: "proposed",
        killed_by: [],
        latency_ms: 118 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_discounts.py::test_zero_coupon_noop"],
    },
    {
      mutant: {
        id: `${runId}_m106`,
        generation: 1,
        parent_ids: [],
        style: "boundary",
        file: "checkout/discounts.py",
        line_start: 22,
        line_end: 23,
        original: "    if discounted < 0:\n        return 0\n",
        replacement: "    if discounted < -100:\n        return 0\n",
        rationale:
          "Allows fixed coupon exceeding subtotal to produce negative order total",
        status: "proposed",
        killed_by: [],
        latency_ms: 140 * paceFactor,
      },
      outcome: "survived",
    },
    {
      mutant: {
        id: `${runId}_m107`,
        generation: 1,
        parent_ids: [],
        style: "time",
        file: "checkout/refunds.py",
        line_start: 45,
        line_end: 45,
        original: "    return RefundReceipt(\n",
        replacement: "    return RefundReceipt(\n",
        rationale: "No-op duplicate dropped by local validity filter",
        status: "proposed",
        killed_by: [],
        latency_ms: 85 * paceFactor,
      },
      outcome: "invalid",
    },
    {
      mutant: {
        id: `${runId}_m108`,
        generation: 1,
        parent_ids: [],
        style: "logic",
        file: "checkout/refunds.py",
        line_start: 44,
        line_end: 44,
        original: "    is_final = order.refunded_cents == order.total_cents\n",
        replacement:
          "    is_final = order.refunded_cents != order.total_cents\n",
        rationale: "Inverts fully_refunded flag on full refund receipt",
        status: "proposed",
        killed_by: [],
        latency_ms: 115 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_refunds.py::test_full_refund_marks_final"],
    },
  ];

  for (const item of gen1Mutants) {
    push(
      45,
      "mutant.proposed",
      item.mutant as unknown as Record<string, unknown>,
    );
  }
  for (const item of gen1Mutants) {
    if (item.outcome === "killed") {
      push(55, "mutant.killed", {
        id: item.mutant.id,
        killed_by: item.killedBy ?? [],
        test_ms: 92 * paceFactor,
      });
    } else if (item.outcome === "survived") {
      push(65, "mutant.survived", {
        id: item.mutant.id,
        test_ms: 104 * paceFactor,
      });
    } else {
      push(35, "mutant.rejected", {
        id: item.mutant.id,
        reason: item.outcome,
      });
    }
  }

  scent = evolveScent(scent, [
    { file: "checkout/refunds.py", start: 41, end: 42 },
    { file: "checkout/discounts.py", start: 22, end: 23 },
  ]);
  push(70, "scent.updated", { lines: scent });

  push(40, "specialists.updated", {
    weights: {
      boundary: 0.29,
      arithmetic: 0.14,
      state: 0.15,
      logic: 0.12,
      guard: 0.12,
      time: 0.09,
      null: 0.09,
    },
  });

  push(40, "gen.finished", {
    generation: 1,
    killed: 4,
    survived: 2,
    rejected: 2,
    wall_ms: 820 * paceFactor,
  });

  // Generation 2: scent concentrates attackers on refunds.py:41-43 and discounts.py:22-23 + breeding
  push(80, "gen.started", {
    generation: 2,
    population: 12,
    target_lines: [
      "checkout/refunds.py:41",
      "checkout/refunds.py:43",
      "checkout/discounts.py:22",
    ],
  });

  const gen2Mutants: Array<{
    mutant: Mutant;
    outcome: "killed" | "survived" | "invalid" | "equivalent";
    killedBy?: string[];
  }> = [
    {
      mutant: {
        id: `${runId}_m201`,
        generation: 2,
        parent_ids: [`${runId}_m103`],
        style: "boundary",
        file: "checkout/refunds.py",
        line_start: 41,
        line_end: 42,
        original:
          '    if amount_cents > remaining_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        replacement:
          '    if amount_cents >= remaining_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        rationale:
          "Escalated from m103: rejects refunding the exact remaining balance on a partially refunded order",
        status: "proposed",
        killed_by: [],
        latency_ms: 120 * paceFactor,
      },
      outcome: "survived",
    },
    {
      mutant: {
        id: `${runId}_m202`,
        generation: 2,
        parent_ids: [],
        style: "state",
        file: "checkout/refunds.py",
        line_start: 43,
        line_end: 43,
        original: "    order.refunded_cents += amount_cents\n",
        replacement: "    order.refunded_cents = amount_cents\n",
        rationale:
          "Overwrites cumulative refunded_cents instead of accumulating across sequential partial refunds",
        status: "proposed",
        killed_by: [],
        latency_ms: 128 * paceFactor,
      },
      outcome: "survived",
    },
    {
      mutant: {
        id: `${runId}_m203`,
        generation: 2,
        parent_ids: [],
        style: "arithmetic",
        file: "checkout/refunds.py",
        line_start: 38,
        line_end: 38,
        original:
          "    remaining_cents = order.total_cents - order.refunded_cents\n",
        replacement:
          "    remaining_cents = order.total_cents + order.refunded_cents\n",
        rationale:
          "Adds refunded amount instead of subtracting when computing remaining balance",
        status: "proposed",
        killed_by: [],
        latency_ms: 112 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_refunds.py::test_refund_after_full_refund_raises"],
    },
    {
      mutant: {
        id: `${runId}_m204`,
        generation: 2,
        parent_ids: [`${runId}_m106`],
        style: "arithmetic",
        file: "checkout/discounts.py",
        line_start: 21,
        line_end: 23,
        original:
          "    discounted = subtotal_cents - coupon_cents\n    if discounted < 0:\n        return 0\n",
        replacement:
          "    discounted = subtotal_cents - coupon_cents\n    if discounted < 0:\n        return discounted\n",
        rationale:
          "Escalated from m106: returns negative cents total whenever coupon exceeds subtotal",
        status: "proposed",
        killed_by: [],
        latency_ms: 124 * paceFactor,
      },
      outcome: "survived",
    },
    {
      mutant: {
        id: `${runId}_m205`,
        generation: 2,
        parent_ids: [],
        style: "guard",
        file: "checkout/refunds.py",
        line_start: 36,
        line_end: 37,
        original:
          '    if amount_cents <= 0:\n        raise ValueError("refund amount must be positive")\n',
        replacement:
          '    if amount_cents == 0:\n        raise ValueError("refund amount must be positive")\n',
        rationale:
          "Allows negative refund amounts to increase remaining balance",
        status: "proposed",
        killed_by: [],
        latency_ms: 109 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_refunds.py::test_negative_refund_rejected"],
    },
    {
      mutant: {
        id: `${runId}_m206`,
        generation: 2,
        parent_ids: [],
        style: "logic",
        file: "checkout/refunds.py",
        line_start: 48,
        line_end: 48,
        original:
          "        remaining_cents=order.total_cents - order.refunded_cents,\n",
        replacement:
          "        remaining_cents=int(order.total_cents - order.refunded_cents),\n",
        rationale: "Equivalent int cast on integer fields",
        status: "proposed",
        killed_by: [],
        latency_ms: 95 * paceFactor,
      },
      outcome: "equivalent",
    },
  ];

  for (const item of gen2Mutants) {
    push(
      45,
      "mutant.proposed",
      item.mutant as unknown as Record<string, unknown>,
    );
  }
  for (const item of gen2Mutants) {
    if (item.outcome === "killed") {
      push(55, "mutant.killed", {
        id: item.mutant.id,
        killed_by: item.killedBy ?? [],
        test_ms: 88 * paceFactor,
      });
    } else if (item.outcome === "survived") {
      push(65, "mutant.survived", {
        id: item.mutant.id,
        test_ms: 102 * paceFactor,
      });
    } else {
      push(35, "mutant.rejected", {
        id: item.mutant.id,
        reason: item.outcome,
      });
    }
  }

  scent = evolveScent(scent, [
    { file: "checkout/refunds.py", start: 41, end: 42 },
    { file: "checkout/refunds.py", start: 43, end: 43 },
    { file: "checkout/discounts.py", start: 21, end: 23 },
  ]);
  push(70, "scent.updated", { lines: scent });

  push(40, "specialists.updated", {
    weights: {
      boundary: 0.34,
      state: 0.22,
      arithmetic: 0.2,
      logic: 0.07,
      guard: 0.07,
      time: 0.05,
      null: 0.05,
    },
  });

  push(40, "gen.finished", {
    generation: 2,
    killed: 2,
    survived: 3,
    rejected: 1,
    wall_ms: 740 * paceFactor,
  });

  // Generation 3: crossover of refund cap + cumulative refund state
  push(80, "gen.started", {
    generation: 3,
    population: 10,
    target_lines: [
      "checkout/refunds.py:41",
      "checkout/refunds.py:42",
      "checkout/refunds.py:43",
    ],
  });

  const gen3Mutants: Array<{
    mutant: Mutant;
    outcome: "killed" | "survived" | "invalid" | "equivalent";
    killedBy?: string[];
  }> = [
    {
      mutant: {
        id: `${runId}_m301`,
        generation: 3,
        parent_ids: [`${runId}_m201`, `${runId}_m202`],
        style: "state",
        file: "checkout/refunds.py",
        line_start: 41,
        line_end: 43,
        original:
          '    if amount_cents > remaining_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n    order.refunded_cents += amount_cents\n',
        replacement:
          '    if amount_cents > order.total_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n    order.refunded_cents += amount_cents\n',
        rationale:
          "Crossover of m201 + m202: validates partial refund against original order.total_cents instead of remaining_cents, allowing repeated partial refunds above 100%",
        status: "proposed",
        killed_by: [],
        latency_ms: 136 * paceFactor,
      },
      outcome: "survived",
    },
    {
      mutant: {
        id: `${runId}_m302`,
        generation: 3,
        parent_ids: [],
        style: "arithmetic",
        file: "checkout/refunds.py",
        line_start: 47,
        line_end: 48,
        original:
          "        amount_cents=amount_cents,\n        remaining_cents=order.total_cents - order.refunded_cents,\n",
        replacement:
          "        amount_cents=amount_cents,\n        remaining_cents=remaining_cents,\n",
        rationale:
          "Reports pre-refund remaining_cents on RefundReceipt instead of post-refund balance because existing test only checks partial_refund does not raise",
        status: "proposed",
        killed_by: [],
        latency_ms: 119 * paceFactor,
      },
      outcome: "survived",
    },
    {
      mutant: {
        id: `${runId}_m303`,
        generation: 3,
        parent_ids: [],
        style: "boundary",
        file: "checkout/refunds.py",
        line_start: 44,
        line_end: 44,
        original: "    is_final = order.refunded_cents == order.total_cents\n",
        replacement:
          "    is_final = order.refunded_cents > order.total_cents\n",
        rationale: "Never marks exact full refund as final",
        status: "proposed",
        killed_by: [],
        latency_ms: 108 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_refunds.py::test_full_refund_marks_final"],
    },
    {
      mutant: {
        id: `${runId}_m304`,
        generation: 3,
        parent_ids: [],
        style: "guard",
        file: "checkout/discounts.py",
        line_start: 19,
        line_end: 20,
        original:
          '    if coupon_cents < 0:\n        raise ValueError("coupon cannot be negative")\n',
        replacement:
          '    if coupon_cents < -1000:\n        raise ValueError("coupon cannot be negative")\n',
        rationale: "Weakens negative coupon check",
        status: "proposed",
        killed_by: [],
        latency_ms: 110 * paceFactor,
      },
      outcome: "killed",
      killedBy: ["tests/test_discounts.py::test_negative_coupon_raises"],
    },
  ];

  for (const item of gen3Mutants) {
    push(
      45,
      "mutant.proposed",
      item.mutant as unknown as Record<string, unknown>,
    );
  }
  for (const item of gen3Mutants) {
    if (item.outcome === "killed") {
      push(55, "mutant.killed", {
        id: item.mutant.id,
        killed_by: item.killedBy ?? [],
        test_ms: 90 * paceFactor,
      });
    } else if (item.outcome === "survived") {
      push(65, "mutant.survived", {
        id: item.mutant.id,
        test_ms: 105 * paceFactor,
      });
    }
  }

  scent = evolveScent(scent, [
    { file: "checkout/refunds.py", start: 41, end: 43 },
    { file: "checkout/refunds.py", start: 47, end: 48 },
  ]);
  push(70, "scent.updated", { lines: scent });

  push(40, "specialists.updated", {
    weights: {
      boundary: 0.32,
      state: 0.28,
      arithmetic: 0.22,
      logic: 0.05,
      guard: 0.05,
      time: 0.04,
      null: 0.04,
    },
  });

  push(40, "gen.finished", {
    generation: 3,
    killed: 2,
    survived: 2,
    rejected: 0,
    wall_ms: 680 * paceFactor,
  });

  const orders = [
    "Your tests cannot tell if a partial refund exceeds or equals the remaining refundable balance. In checkout/refunds.py lines 41 to 43, boundary and cap mutations allowed over-refunding or blocked exact remaining-balance refunds. Add tests that refund the exact remaining cents after a partial refund and assert ValueError one cent above the remaining balance.",
    "Your tests do not assert cumulative state or receipt fields on partial_refund. In checkout/refunds.py lines 43 to 48, overwriting order.refunded_cents and returning stale remaining_cents both passed because the suite only checked that partial_refund did not raise. Assert post-refund order.refunded_cents and receipt.remaining_cents across two sequential partial refunds.",
    "Your tests do not verify the zero-floor clamp on fixed discounts. In checkout/discounts.py lines 21 to 23, allowing discounted totals below zero was not caught. Add a test applying a coupon larger than subtotal_cents and assert the returned total equals 0.",
  ];

  push(90, "cord.pulled", {
    survivor_ids: [
      `${runId}_m103`,
      `${runId}_m106`,
      `${runId}_m201`,
      `${runId}_m202`,
      `${runId}_m204`,
      `${runId}_m301`,
      `${runId}_m302`,
    ],
    round: 1,
  });

  push(60, "ticket.stage", { ticket_id: "CHK-104", stage: "rework" });
  push(70, "rework.sent", { orders });

  push(80, "run.finished", {
    verdict: "cord",
    inference_mode: "mock",
    round: 1,
    orders,
    metrics: {
      attacks: 18,
      valid: 15,
      killed: 8,
      survived: 7,
      rejected: 3,
      wall_ms: 2240 * paceFactor,
      model_calls: 33,
      prompt_tokens: null,
      completion_tokens: null,
      cost_usd: null,
      open_model_share: null,
    },
  });

  push(40, "receipt.ready", {
    path_md: `.andon/receipts/${runId}.md`,
    path_json: `.andon/receipts/${runId}.json`,
  });

  return events;
}

function buildShipRoundEvents(
  runId = "r_fix_02_ship",
  baseIso = "2026-12-15T05:01:00.000Z",
  ultra = true,
  paceFactor = 1,
  round = 2,
): EventEnvelope[] {
  const baseMs = Date.parse(baseIso);
  const events: EventEnvelope[] = [];
  let seq = 1;
  let t = 0;

  const push = (
    dtMs: number,
    type: EventEnvelope["type"],
    data: Record<string, unknown>,
  ) => {
    t += Math.round(dtMs * paceFactor);
    events.push({
      ts: tsOffset(baseMs, t),
      run_id: runId,
      seq: seq++,
      type,
      data,
    });
  };

  let scent = buildUniformScent(DEMO_REFUNDS_HUNKS, 0.1);

  push(0, "run.started", {
    repo: "demo/checkout",
    base: "demo-base",
    task: "Add partial refunds with a cap at the remaining refundable amount (rework verified)",
    ultra,
    inference_mode: "mock",
    ticket_id: "CHK-104",
    round,
    changed_lines: 23,
    hunks: DEMO_REFUNDS_HUNKS,
  });

  push(70, "ticket.stage", { ticket_id: "CHK-104", stage: "assembly" });
  push(110, "ticket.stage", { ticket_id: "CHK-104", stage: "inspection" });
  push(50, "scent.updated", { lines: scent });

  const waves: Array<
    Array<{
      id: string;
      style: string;
      file: string;
      start: number;
      end: number;
      orig: string;
      repl: string;
      why: string;
      test: string;
    }>
  > = [
    [
      {
        id: `${runId}_m101`,
        style: "boundary",
        file: "checkout/refunds.py",
        start: 41,
        end: 42,
        orig: '    if amount_cents > remaining_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        repl: '    if amount_cents > remaining_cents + 1:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        why: "Allows refund one cent above remaining balance",
        test: "tests/test_refunds.py::test_refund_one_cent_over_remaining_raises",
      },
      {
        id: `${runId}_m102`,
        style: "boundary",
        file: "checkout/refunds.py",
        start: 41,
        end: 42,
        orig: '    if amount_cents > remaining_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        repl: '    if amount_cents >= remaining_cents:\n        raise ValueError("refund exceeds remaining refundable balance")\n',
        why: "Blocks exact remaining balance refund",
        test: "tests/test_refunds.py::test_refund_exact_remaining_cents",
      },
      {
        id: `${runId}_m103`,
        style: "state",
        file: "checkout/refunds.py",
        start: 43,
        end: 43,
        orig: "    order.refunded_cents += amount_cents\n",
        repl: "    order.refunded_cents = amount_cents\n",
        why: "Overwrites cumulative refunded balance across sequential partial refunds",
        test: "tests/test_refunds.py::test_sequential_partial_refunds_accumulate",
      },
      {
        id: `${runId}_m104`,
        style: "arithmetic",
        file: "checkout/discounts.py",
        start: 22,
        end: 23,
        orig: "    if discounted < 0:\n        return 0\n",
        repl: "    if discounted < -100:\n        return 0\n",
        why: "Permits negative order total when fixed discount exceeds subtotal",
        test: "tests/test_discounts.py::test_coupon_above_subtotal_clamps_to_zero",
      },
    ],
    [
      {
        id: `${runId}_m201`,
        style: "arithmetic",
        file: "checkout/refunds.py",
        start: 48,
        end: 48,
        orig: "        remaining_cents=order.total_cents - order.refunded_cents,\n",
        repl: "        remaining_cents=remaining_cents,\n",
        why: "Returns stale pre-refund remaining_cents on receipt",
        test: "tests/test_refunds.py::test_partial_refund_receipt_fields",
      },
      {
        id: `${runId}_m202`,
        style: "logic",
        file: "checkout/refunds.py",
        start: 44,
        end: 44,
        orig: "    is_final = order.refunded_cents == order.total_cents\n",
        repl: "    is_final = order.refunded_cents >= order.total_cents - 1\n",
        why: "Marks order fully refunded when 1 cent remains",
        test: "tests/test_refunds.py::test_partial_refund_one_cent_short_not_final",
      },
      {
        id: `${runId}_m203`,
        style: "guard",
        file: "checkout/refunds.py",
        start: 36,
        end: 36,
        orig: "    if amount_cents <= 0:\n",
        repl: "    if amount_cents < 0:\n",
        why: "Allows zero-cent refund call",
        test: "tests/test_refunds.py::test_zero_refund_rejected",
      },
      {
        id: `${runId}_m204`,
        style: "state",
        file: "checkout/refunds.py",
        start: 41,
        end: 41,
        orig: "    if amount_cents > remaining_cents:\n",
        repl: "    if amount_cents > order.total_cents:\n",
        why: "Checks total_cents instead of remaining_cents",
        test: "tests/test_refunds.py::test_sequential_partial_refunds_accumulate",
      },
    ],
    [
      {
        id: `${runId}_m301`,
        style: "null",
        file: "checkout/refunds.py",
        start: 49,
        end: 49,
        orig: "        fully_refunded=is_final,\n",
        repl: "        fully_refunded=False,\n",
        why: "Hardcodes fully_refunded to False even after balance reaches zero",
        test: "tests/test_refunds.py::test_refund_exact_remaining_cents",
      },
      {
        id: `${runId}_m302`,
        style: "time",
        file: "checkout/discounts.py",
        start: 19,
        end: 19,
        orig: "    if coupon_cents < 0:\n",
        repl: "    if coupon_cents <= 0:\n",
        why: "Rejects zero-cent coupon",
        test: "tests/test_discounts.py::test_zero_coupon_noop",
      },
      {
        id: `${runId}_m303`,
        style: "arithmetic",
        file: "checkout/discounts.py",
        start: 21,
        end: 21,
        orig: "    discounted = subtotal_cents - coupon_cents\n",
        repl: "    discounted = subtotal_cents + coupon_cents\n",
        why: "Adds coupon instead of subtracting",
        test: "tests/test_discounts.py::test_fixed_coupon_reduces_total",
      },
      {
        id: `${runId}_m304`,
        style: "boundary",
        file: "checkout/refunds.py",
        start: 39,
        end: 39,
        orig: "    if remaining_cents <= 0:\n",
        repl: "    if remaining_cents < 0:\n",
        why: "Skips zero remaining balance guard",
        test: "tests/test_refunds.py::test_refund_after_full_refund_raises",
      },
    ],
  ];

  waves.forEach((wave, idx) => {
    const gen = idx + 1;
    push(70, "gen.started", {
      generation: gen,
      population: wave.length,
      target_lines: wave.map((w) => `${w.file}:${w.start}`),
    });

    for (const w of wave) {
      push(40, "mutant.proposed", {
        id: w.id,
        generation: gen,
        parent_ids: [],
        style: w.style,
        file: w.file,
        line_start: w.start,
        line_end: w.end,
        original: w.orig,
        replacement: w.repl,
        rationale: w.why,
        status: "proposed",
        killed_by: [],
        latency_ms: 105 * paceFactor,
      });
    }

    for (const w of wave) {
      push(50, "mutant.killed", {
        id: w.id,
        killed_by: [w.test],
        test_ms: 82 * paceFactor,
      });
    }

    scent = evolveScent(scent, [], 0.5, 1.0);
    push(60, "scent.updated", { lines: scent });

    const uniformWeights = Object.fromEntries(
      ATTACK_STYLES.map((s) => [
        s,
        Number((1 / ATTACK_STYLES.length).toFixed(3)),
      ]),
    );
    push(35, "specialists.updated", { weights: uniformWeights });

    push(40, "gen.finished", {
      generation: gen,
      killed: wave.length,
      survived: 0,
      rejected: 0,
      wall_ms: 610 * paceFactor,
    });
  });

  push(70, "ticket.stage", { ticket_id: "CHK-104", stage: "shipped" });

  push(60, "run.finished", {
    verdict: "pass",
    inference_mode: "mock",
    round,
    metrics: {
      attacks: 12,
      valid: 12,
      killed: 12,
      survived: 0,
      rejected: 0,
      wall_ms: 1830 * paceFactor,
      model_calls: 24,
      prompt_tokens: null,
      completion_tokens: null,
      cost_usd: null,
      open_model_share: null,
    },
  });

  push(40, "receipt.ready", {
    path_md: `.andon/receipts/${runId}.md`,
    path_json: `.andon/receipts/${runId}.json`,
  });

  return events;
}

function buildUnverifiedEvents(
  runId = "r_fix_03_unverified",
  baseIso = "2026-12-15T05:03:00.000Z",
): EventEnvelope[] {
  const baseMs = Date.parse(baseIso);
  return [
    {
      ts: tsOffset(baseMs, 0),
      run_id: runId,
      seq: 1,
      type: "run.started",
      data: {
        repo: "demo/checkout",
        base: "demo-base",
        task: "Add partial refunds without test coverage on receipt builder",
        ultra: true,
        inference_mode: "mock",
        ticket_id: "CHK-109",
        round: 1,
        changed_lines: 16,
        hunks: DEMO_REFUNDS_HUNKS,
      },
    },
    {
      ts: tsOffset(baseMs, 90),
      run_id: runId,
      seq: 2,
      type: "ticket.stage",
      data: { ticket_id: "CHK-109", stage: "inspection" },
    },
    {
      ts: tsOffset(baseMs, 240),
      run_id: runId,
      seq: 3,
      type: "run.finished",
      data: {
        verdict: "unverified",
        inference_mode: "mock",
        uncovered: ["checkout/refunds.py:45", "checkout/refunds.py:48"],
        message:
          "Unverified inspection: 2 changed executable lines have zero covering tests in coverage map.",
        metrics: {
          attacks: 0,
          valid: 0,
          killed: 0,
          survived: 0,
          rejected: 0,
          wall_ms: 240,
          model_calls: 0,
          prompt_tokens: null,
          completion_tokens: null,
          cost_usd: null,
          open_model_share: null,
        },
      },
    },
    {
      ts: tsOffset(baseMs, 280),
      run_id: runId,
      seq: 4,
      type: "receipt.ready",
      data: {
        path_md: `.andon/receipts/${runId}.md`,
        path_json: `.andon/receipts/${runId}.json`,
      },
    },
  ];
}

function interleaveByTimestamp(
  a: EventEnvelope[],
  b: EventEnvelope[],
): EventEnvelope[] {
  return [...a, ...b].sort((x, y) => {
    const diff = Date.parse(x.ts) - Date.parse(y.ts);
    if (diff !== 0) return diff;
    return x.seq - y.seq;
  });
}

export const FIXTURE_SCENARIOS: Record<FixtureScenarioId, FixtureScenario> = {
  full_loop: {
    id: "full_loop",
    label: "Full Factory Loop (Cord -> Rework -> Ship)",
    description:
      "Round 1 pulls the Andon cord on surviving refund bugs; Round 2 verifies hardened tests and ships.",
    events: [
      ...buildCordRoundEvents(
        "r_fix_01_cord",
        "2026-12-15T05:00:00.000Z",
        true,
        1,
      ),
      ...buildShipRoundEvents(
        "r_fix_02_ship",
        "2026-12-15T05:01:00.000Z",
        true,
        1,
        2,
      ),
    ],
  },
  cord_round: {
    id: "cord_round",
    label: "Round 1: Cord Pulled (Weak Tests)",
    description:
      "Swarm concentrates pheromone on partial_refund cap & state lines; 7 mutants survive and pull the cord.",
    events: buildCordRoundEvents(
      "r_fix_01_cord",
      "2026-12-15T05:00:00.000Z",
      true,
      1,
    ),
  },
  ship_round: {
    id: "ship_round",
    label: "Round 2: Clean Pass & Shipped Receipt",
    description:
      "Hardened tests kill every mutant across 3 generations; ticket moves to SHIPPED with receipt.",
    events: buildShipRoundEvents(
      "r_fix_02_ship",
      "2026-12-15T05:01:00.000Z",
      true,
      1,
      1,
    ),
  },
  compare_pair: {
    id: "compare_pair",
    label: "Compare Pair (Ultra: ON vs Ultra: OFF — Mock Fixture)",
    description:
      "Two concurrent run_ids driving ?compare=1 stacked layout with mock fixture timing (not a live benchmark).",
    events: interleaveByTimestamp(
      buildShipRoundEvents(
        "r_cmp_ultra_on",
        "2026-12-15T05:02:00.000Z",
        true,
        1,
        1,
      ),
      buildShipRoundEvents(
        "r_cmp_ultra_off",
        "2026-12-15T05:02:00.000Z",
        false,
        2.4,
        1,
      ),
    ),
  },
  unverified_guardrail: {
    id: "unverified_guardrail",
    label: "Unverified Guardrail (Uncovered Lines)",
    description:
      "Demonstrates DECISIONS.md D6 unverified verdict when changed executable lines have no covering tests.",
    events: buildUnverifiedEvents(
      "r_fix_03_unverified",
      "2026-12-15T05:03:00.000Z",
    ),
  },
};

export function serializeFixtureToJsonl(events: EventEnvelope[]): string {
  return events.map((ev) => JSON.stringify(ev)).join("\n") + "\n";
}

export function parseJsonlEvents(jsonlText: string): EventEnvelope[] {
  const events: EventEnvelope[] = [];
  for (const rawLine of jsonlText.split(/\r?\n/)) {
    const trimmed = rawLine.trim();
    if (!trimmed) continue;
    try {
      const parsed: unknown = JSON.parse(trimmed);
      if (isValidEventEnvelope(parsed)) {
        events.push(parsed);
      }
    } catch {
      // Ignore malformed line gracefully
    }
  }
  return events;
}
