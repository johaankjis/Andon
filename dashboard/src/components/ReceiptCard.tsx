import React from "react";
import { RunState } from "../types";
import {
  formatHonestCost,
  formatHonestOpenShare,
  selectElapsedMs,
  selectMutantCounts,
  SessionYieldSummary,
} from "../state/reducer";

export interface ReceiptCardProps {
  run: RunState | null;
  yieldSummary: SessionYieldSummary;
  nowMs: number;
}

export const ReceiptCard: React.FC<ReceiptCardProps> = ({
  run,
  yieldSummary,
  nowMs,
}) => {
  const counts = selectMutantCounts(run);
  const elapsedMs = selectElapsedMs(run, nowMs);
  const costDisplay = formatHonestCost(run);
  const openShareDisplay = formatHonestOpenShare(run);

  const escapeRateText =
    counts.valid > 0
      ? `${((counts.survived / counts.valid) * 100).toFixed(1)}%`
      : "—";

  const yieldText =
    yieldSummary.yieldPercent !== null
      ? `${yieldSummary.yieldPercent.toFixed(0)}%`
      : "—";

  const yieldSublabel =
    yieldSummary.firstPassCandidates > 0
      ? `${yieldSummary.firstPassRuns}/${yieldSummary.firstPassCandidates} 1st-try pass`
      : yieldSummary.evaluatedRuns > 0
        ? `${yieldSummary.passedRuns}/${yieldSummary.evaluatedRuns} passed`
        : "awaiting completed run";

  const secondsSublabel = !run
    ? "standby"
    : run.source === "fixture"
      ? "fixture replay span"
      : run.inferenceMode === "mock"
        ? "mock wall time"
        : run.inferenceMode === "live"
          ? "live wall time"
          : "elapsed";

  const verdictStamp = !run?.verdict
    ? {
        label: run ? "IN PROGRESS" : "STANDBY",
        cls: "bg-slate-800 text-slate-300 border-slate-700",
      }
    : run.verdict === "pass"
      ? {
          label: "SHIPPED // VERIFIED RECEIPT",
          cls: "bg-emerald-950 text-emerald-300 border-emerald-500 font-bold",
        }
      : run.verdict === "cord"
        ? {
            label: "CORD PULLED // LINE STOPPED",
            cls: "bg-red-950 text-red-200 border-red-500 font-bold",
          }
        : run.verdict === "escalate"
          ? {
              label: "ESCALATED // HUMAN REVIEW",
              cls: "bg-red-950 text-amber-200 border-red-400 font-bold",
            }
          : {
              label: "UNVERIFIED // NO CLEAN CLAIM",
              cls: "bg-amber-950 text-amber-200 border-amber-400 font-bold",
            };

  return (
    <section
      aria-label="Inspection receipt and metrics"
      data-testid="receipt-metrics-panel"
      className={`bg-floor-panel border rounded-md flex flex-col min-h-[250px] transition-all duration-300 ${
        run?.verdict === "pass"
          ? "border-emerald-500/80 shadow-[0_0_24px_rgba(16,185,129,0.16)]"
          : run?.verdict === "unverified"
            ? "border-amber-400/70"
            : "border-floor-border"
      }`}
    >
      <div className="px-4 py-3 border-b border-floor-border flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-mono text-sm font-bold tracking-wider text-slate-200 uppercase">
          RECEIPT &amp; METRICS
        </h2>
        <span
          data-testid="receipt-verdict-stamp"
          className={`font-mono text-sm px-2.5 py-0.5 rounded border ${verdictStamp.cls}`}
        >
          {verdictStamp.label}
        </span>
      </div>

      <div className="p-4 flex-1 flex flex-col justify-between gap-4">
        {/* 6 Required Metrics Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 font-mono">
          <div className="rounded border border-floor-border bg-floor-bg/80 p-3">
            <div className="text-sm text-slate-400">YIELD</div>
            <div
              data-testid="metric-yield"
              className="text-xl font-bold text-white mt-0.5"
            >
              {yieldText}
            </div>
            <div className="text-sm text-slate-400 mt-0.5">{yieldSublabel}</div>
          </div>

          <div className="rounded border border-floor-border bg-floor-bg/80 p-3">
            <div className="text-sm text-slate-400">CAUGHT</div>
            <div
              data-testid="metric-caught"
              className="text-xl font-bold text-emerald-300 mt-0.5"
            >
              {counts.killed}
            </div>
            <div className="text-sm text-slate-400 mt-0.5">
              of {counts.valid} valid attacks
            </div>
          </div>

          <div className="rounded border border-floor-border bg-floor-bg/80 p-3">
            <div className="text-sm text-slate-400">ESCAPE RATE</div>
            <div
              data-testid="metric-escape"
              className={`text-xl font-bold mt-0.5 ${
                counts.survived > 0 ? "text-amber-300" : "text-emerald-300"
              }`}
            >
              {escapeRateText}
            </div>
            <div className="text-sm text-slate-400 mt-0.5">
              {counts.survived} survived
            </div>
          </div>

          <div className="rounded border border-floor-border bg-floor-bg/80 p-3">
            <div className="text-sm text-slate-400">SECONDS</div>
            <div
              data-testid="metric-seconds"
              className="text-xl font-bold text-white mt-0.5"
            >
              {elapsedMs !== null ? `${(elapsedMs / 1000).toFixed(2)}s` : "—"}
            </div>
            <div className="text-sm text-slate-400 mt-0.5">
              {secondsSublabel}
            </div>
          </div>

          <div className="rounded border border-floor-border bg-floor-bg/80 p-3">
            <div className="text-sm text-slate-400">COST</div>
            <div
              data-testid="metric-cost"
              className={`text-xl font-bold mt-0.5 ${
                costDisplay.measured ? "text-white" : "text-slate-400"
              }`}
            >
              {costDisplay.value}
            </div>
            <div className="text-sm text-slate-400 mt-0.5">
              {costDisplay.detail}
            </div>
          </div>

          <div className="rounded border border-floor-border bg-floor-bg/80 p-3">
            <div className="text-sm text-slate-400">OPEN %</div>
            <div
              data-testid="metric-open-share"
              className={`text-xl font-bold mt-0.5 ${
                openShareDisplay.measured ? "text-amber-200" : "text-slate-400"
              }`}
            >
              {openShareDisplay.value}
            </div>
            <div className="text-sm text-slate-400 mt-0.5">
              {openShareDisplay.detail}
            </div>
          </div>
        </div>

        {/* Receipt Footer & Token/Call Breakdown */}
        {run && (
          <div className="rounded border border-floor-border bg-floor-elevated/70 px-3 py-2.5 font-mono text-sm space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2 text-slate-300">
              <span>
                ATTACKS: <strong>{run.metrics?.attacks ?? counts.total}</strong>{" "}
                • REJECTED:{" "}
                <strong>{run.metrics?.rejected ?? counts.rejected}</strong> •
                MODEL CALLS: <strong>{run.metrics?.model_calls ?? "—"}</strong>
              </span>
              <span>
                MODE:{" "}
                <strong
                  className={
                    run.inferenceMode === "live" && run.source !== "fixture"
                      ? "text-emerald-300"
                      : "text-amber-200"
                  }
                >
                  {run.source === "fixture"
                    ? "FIXTURE (MOCK)"
                    : run.inferenceMode.toUpperCase()}
                </strong>
              </span>
            </div>

            {run.inferenceMode === "live" &&
              run.source !== "fixture" &&
              (run.metrics?.prompt_tokens !== null ||
                run.metrics?.completion_tokens !== null) && (
                <div className="text-slate-400">
                  TOKENS: {run.metrics?.prompt_tokens ?? 0} prompt /{" "}
                  {run.metrics?.completion_tokens ?? 0} completion
                </div>
              )}

            {run.receipt && (run.receipt.pathMd || run.receipt.pathJson) && (
              <div
                data-testid="receipt-paths"
                className="text-emerald-300 pt-0.5 break-all"
              >
                RECEIPT: {run.receipt.pathMd ?? run.receipt.pathJson}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
};
