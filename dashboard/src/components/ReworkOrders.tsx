import React, { useState } from "react";
import { RunState } from "../types";

export interface ReworkOrdersProps {
  run: RunState | null;
}

export const ReworkOrders: React.FC<ReworkOrdersProps> = ({ run }) => {
  const [copied, setCopied] = useState(false);
  const orders = run?.reworkOrders ?? [];

  const handleCopy = () => {
    if (orders.length === 0) return;
    const formatted = orders.map((o, i) => `${i + 1}. ${o}`).join("\n\n");
    if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
      void navigator.clipboard.writeText(formatted).then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1800);
      });
    }
  };

  return (
    <section
      aria-label="Rework orders"
      data-testid="rework-orders-panel"
      className={`bg-floor-panel border rounded-md flex flex-col min-h-[250px] transition-colors ${
        orders.length > 0 || run?.cordPulled
          ? "border-red-500/70"
          : "border-floor-border"
      }`}
    >
      <div className="px-4 py-3 border-b border-floor-border flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <h2 className="font-mono text-sm font-bold tracking-wider text-slate-200 uppercase">
            REWORK ORDERS // BUILDER FEEDBACK
          </h2>
          {orders.length > 0 && (
            <span className="font-mono text-sm font-bold px-2 py-0.5 rounded bg-red-900/90 text-red-100 border border-red-500/60">
              {orders.length} ACTIVE
            </span>
          )}
        </div>

        {orders.length > 0 && (
          <button
            type="button"
            onClick={handleCopy}
            className="font-mono text-sm px-2.5 py-1 rounded border border-floor-border bg-floor-elevated text-slate-200 hover:border-amber-400"
          >
            {copied ? "COPIED" : "COPY ORDERS"}
          </button>
        )}
      </div>

      <div className="p-4 flex-1">
        {orders.length > 0 ? (
          <ol data-testid="rework-orders-list" className="space-y-3">
            {orders.map((order, idx) => (
              <li
                key={`${idx}-${order.slice(0, 24)}`}
                data-testid={`rework-order-${idx + 1}`}
                className="rounded border border-red-500/40 bg-red-950/20 p-3 flex items-start gap-3"
              >
                <span className="font-mono text-sm font-bold px-2 py-0.5 rounded bg-amber-500 text-slate-950 shrink-0">
                  {String(idx + 1).padStart(2, "0")}
                </span>
                <p className="text-sm leading-relaxed text-slate-100">
                  {order}
                </p>
              </li>
            ))}
          </ol>
        ) : run?.verdict === "pass" ? (
          <div className="h-full min-h-[160px] rounded border border-emerald-600/40 bg-emerald-950/20 p-4 flex flex-col justify-center">
            <div className="font-mono text-sm font-bold text-emerald-300 mb-1">
              GATE CLEARED — ZERO REWORK ORDERS
            </div>
            <p className="text-sm text-slate-300">
              Every valid mutant injected across {run.totalGenerationsSeen || 1}{" "}
              generation(s) was killed by the covering test suite.
            </p>
          </div>
        ) : run?.verdict === "unverified" ? (
          <div
            data-testid="unverified-diagnostic"
            className="h-full min-h-[160px] rounded border border-amber-400/50 bg-amber-950/25 p-4 space-y-2"
          >
            <div className="font-mono text-sm font-bold text-amber-200">
              INSPECTION UNVERIFIED — CANNOT CERTIFY CLEAN CHANGE
            </div>
            <p className="text-sm text-slate-200">
              {run.message ||
                "Baseline failure, uncovered executable lines, or empty evaluated population prevented verification."}
            </p>
            {run.uncoveredLines.length > 0 && (
              <div className="font-mono text-sm text-amber-200 pt-1">
                Uncovered changed lines: {run.uncoveredLines.join(", ")}
              </div>
            )}
          </div>
        ) : run?.verdict === "escalate" ? (
          <div className="h-full min-h-[160px] rounded border border-red-500/60 bg-red-950/30 p-4 flex flex-col justify-center">
            <div className="font-mono text-sm font-bold text-red-200 mb-1">
              MAX REWORK ROUNDS EXCEEDED — ESCALATED TO HUMAN
            </div>
            <p className="text-sm text-slate-200">
              Surviving defects remained after {run.round} rounds. Automated
              shipping is halted pending human engineering review.
            </p>
          </div>
        ) : (
          <div className="h-full min-h-[160px] flex flex-col justify-center items-center text-center p-4 font-mono text-sm text-slate-400">
            <p>
              {run
                ? "Inspection running — rework orders emit on cord.pulled / rework.sent if any mutant survives."
                : "No active rework orders. Orders describe test blind spots in plain language, never code patches."}
            </p>
          </div>
        )}
      </div>
    </section>
  );
};
