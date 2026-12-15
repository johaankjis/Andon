import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../App";

class MockEventSource {
  static instances: MockEventSource[] = [];
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSED = 2;

  url: string;
  readyState = MockEventSource.CONNECTING;
  onopen: ((ev: Event) => void) | null = null;
  onmessage: ((ev: MessageEvent) => void) | null = null;
  onerror: ((ev: Event) => void) | null = null;
  private listeners: Record<string, EventListener[]> = {};

  constructor(url: string) {
    this.url = url;
    MockEventSource.instances.push(this);
  }

  addEventListener(type: string, listener: EventListener): void {
    if (!this.listeners[type]) {
      this.listeners[type] = [];
    }
    this.listeners[type].push(listener);
  }

  removeEventListener(type: string, listener: EventListener): void {
    this.listeners[type] = (this.listeners[type] ?? []).filter(
      (l) => l !== listener,
    );
  }

  emitOpen(): void {
    this.readyState = MockEventSource.OPEN;
    this.onopen?.(new Event("open"));
  }

  emitMessage(data: unknown, eventName = "message"): void {
    const msg = new MessageEvent(eventName, {
      data: JSON.stringify(data),
    });
    if (eventName === "message") {
      this.onmessage?.(msg);
    } else {
      for (const listener of this.listeners[eventName] ?? []) {
        listener(msg);
      }
    }
  }

  close(): void {
    this.readyState = MockEventSource.CLOSED;
  }
}

describe("Factory Floor Dashboard App", () => {
  beforeEach(() => {
    MockEventSource.instances = [];
    vi.stubGlobal("EventSource", MockEventSource);
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/runs")) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes("/runs/r_sse_1")) {
          return new Response(
            JSON.stringify({
              run_id: "r_sse_1",
              hunks: [
                {
                  file: "checkout/refunds.py",
                  start: 41,
                  end: 42,
                  text: "    if amount > remaining:\n        raise ValueError('cap')\n",
                },
              ],
            }),
            { status: 200 },
          );
        }
        return new Response("Not Found", { status: 404 });
      }),
    );
    window.history.replaceState({}, "", "/");
  });

  afterEach(() => {
    window.history.replaceState({}, "", "/");
    vi.unstubAllGlobals();
  });

  it("streams real EventSource events, turns top bar red on cord.pulled, and transitions cleanly to fixture replay and back", async () => {
    render(<App />);

    expect(MockEventSource.instances.length).toBeGreaterThan(0);
    const es = MockEventSource.instances[0];
    expect(es.url).toContain("/events/stream");

    await act(async () => {
      es.emitOpen();
      es.emitMessage({
        ts: "2026-12-15T05:10:00Z",
        run_id: "r_sse_1",
        seq: 1,
        type: "run.started",
        data: {
          repo: "demo/checkout",
          base: "HEAD~1",
          task: "Verify partial refund cap",
          ultra: true,
          inference_mode: "mock",
          ticket_id: "CHK-200",
        },
      });
    });

    expect(screen.getByTestId("line-status-value")).toHaveTextContent(
      "RUNNING",
    );
    expect(screen.getByTestId("ultra-badge-value")).toHaveTextContent("ON");

    // Emit named SSE events (verifying named SSE frame support too!)
    await act(async () => {
      es.emitMessage(
        {
          ts: "2026-12-15T05:10:01Z",
          run_id: "r_sse_1",
          seq: 2,
          type: "mutant.proposed",
          data: {
            id: "m_sse_1",
            generation: 1,
            parent_ids: [],
            style: "boundary",
            file: "checkout/refunds.py",
            line_start: 41,
            line_end: 41,
            original: "    if amount > remaining:\n",
            replacement: "    if amount >= remaining:\n",
            rationale: "Exact cap boundary rejected",
            status: "proposed",
            killed_by: [],
            latency_ms: 95,
          },
        },
        "mutant.proposed",
      );
      es.emitMessage(
        {
          ts: "2026-12-15T05:10:02Z",
          run_id: "r_sse_1",
          seq: 3,
          type: "mutant.survived",
          data: { id: "m_sse_1", test_ms: 80 },
        },
        "mutant.survived",
      );
      es.emitMessage(
        {
          ts: "2026-12-15T05:10:03Z",
          run_id: "r_sse_1",
          seq: 4,
          type: "cord.pulled",
          data: { survivor_ids: ["m_sse_1"], round: 1 },
        },
        "cord.pulled",
      );
      es.emitMessage(
        {
          ts: "2026-12-15T05:10:04Z",
          run_id: "r_sse_1",
          seq: 5,
          type: "rework.sent",
          data: {
            orders: [
              "Add a boundary test refunding the exact remaining refundable balance.",
            ],
          },
        },
        "rework.sent",
      );
    });

    expect(screen.getByTestId("top-bar")).toHaveAttribute(
      "data-cord-pulled",
      "true",
    );
    expect(screen.getByTestId("line-status-value")).toHaveTextContent(
      "STOPPED",
    );
    expect(screen.getByTestId("stage-rework")).toHaveAttribute(
      "data-active",
      "true",
    );
    expect(screen.getByTestId("rework-order-1")).toHaveTextContent(
      "Add a boundary test refunding the exact remaining refundable balance.",
    );
    expect(
      screen.getByTestId("scent-row-checkout/refunds.py:41"),
    ).toHaveAttribute("data-survivor-line", "true");
    expect(screen.getByTestId("metric-cost")).toHaveTextContent("N/A");
    expect(screen.getByTestId("metric-open-share")).toHaveTextContent("N/A");

    // Transition to instant fixture replay (ship_round) and verify shipped state
    fireEvent.change(screen.getByTestId("fixture-scenario-select"), {
      target: { value: "ship_round" },
    });
    await act(async () => {
      fireEvent.click(screen.getByTestId("feed-fixture-btn"));
      await Promise.resolve();
    });
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Replay speed"), {
        target: { value: "100" },
      });
    });

    expect(screen.getByTestId("line-status-value")).toHaveTextContent(
      "SHIPPED",
    );
    expect(screen.getByTestId("receipt-verdict-stamp")).toHaveTextContent(
      "SHIPPED // VERIFIED RECEIPT",
    );

    // Transition back to LIVE SSE removes fixture runs and restores r_sse_1
    await act(async () => {
      fireEvent.click(screen.getByTestId("feed-live-btn"));
    });
    expect(screen.getByTestId("line-status-value")).toHaveTextContent(
      "STOPPED",
    );
  });

  it("renders stacked two-run compare view when ?compare=1 is active", async () => {
    window.history.replaceState(
      {},
      "",
      "/?compare=1&fixture=1&scenario=compare_pair",
    );

    render(<App />);

    expect(screen.getByTestId("compare-view")).toBeInTheDocument();
    expect(screen.getByTestId("compare-honesty-banner")).toHaveTextContent(
      "NO LIVE SPEEDUP OR COST BENCHMARK CLAIMS",
    );

    // Switch speed to instant to finish replay of both compare runs
    await act(async () => {
      fireEvent.change(screen.getByLabelText("Replay speed"), {
        target: { value: "100" },
      });
    });

    expect(
      screen.getByTestId("compare-lane-r_cmp_ultra_on"),
    ).toBeInTheDocument();
    expect(
      screen.getByTestId("compare-lane-r_cmp_ultra_off"),
    ).toBeInTheDocument();
  });

  it("loads GET /runs history, toggles corner alarm mute, and displays unverified guardrail state", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/runs")) {
          return new Response(
            JSON.stringify([
              {
                run_id: "r_hist_pass",
                repo: "demo/checkout",
                task: "Historical verified pass",
                verdict: "pass",
                ultra: true,
                inference_mode: "mock",
              },
              {
                run_id: "r_hist_unv",
                repo: "demo/checkout",
                task: "Historical uncovered lines",
                verdict: "unverified",
                ultra: false,
                inference_mode: "mock",
              },
            ]),
            { status: 200 },
          );
        }
        if (url.includes("/runs/r_hist_unv")) {
          return new Response(
            JSON.stringify({
              run_id: "r_hist_unv",
              verdict: "unverified",
              inference_mode: "mock",
              uncovered: ["checkout/refunds.py:48"],
              message: "Changed line 48 has zero covering tests.",
              hunks: [
                {
                  file: "checkout/refunds.py",
                  start: 48,
                  end: 48,
                  text: "        remaining_cents=order.total_cents - order.refunded_cents,\n",
                },
              ],
            }),
            { status: 200 },
          );
        }
        return new Response(
          JSON.stringify({
            run_id: "r_hist_pass",
            verdict: "pass",
            inference_mode: "mock",
            hunks: [
              {
                file: "checkout/refunds.py",
                start: 35,
                end: 35,
                text: "def partial_refund(order, amount_cents):\n",
              },
            ],
          }),
          { status: 200 },
        );
      }),
    );

    await act(async () => {
      render(<App />);
    });

    // Latest historical run is r_hist_unv (UNVERIFIED)
    expect(screen.getByTestId("line-status-value")).toHaveTextContent(
      "UNVERIFIED",
    );
    expect(screen.getByTestId("unverified-diagnostic")).toHaveTextContent(
      "Changed line 48 has zero covering tests.",
    );

    // Toggle corner alarm mute
    const muteBtn = screen.getByTestId("mute-toggle-btn");
    expect(muteBtn).toHaveTextContent("ALARM: ARMED");
    fireEvent.click(muteBtn);
    expect(muteBtn).toHaveTextContent("ALARM: MUTED");

    // Open Run History drawer and select r_hist_pass
    fireEvent.click(screen.getByTestId("toggle-history-btn"));
    expect(screen.getByTestId("run-history-drawer")).toBeInTheDocument();
    expect(screen.getByTestId("history-run-r_hist_pass")).toBeInTheDocument();

    await act(async () => {
      fireEvent.click(screen.getByText("r_hist_pass"));
    });
    expect(screen.getByTestId("line-status-value")).toHaveTextContent(
      "SHIPPED",
    );
  });
});
