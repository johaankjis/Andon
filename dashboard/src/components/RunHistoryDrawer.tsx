import React from "react";
import { RunState } from "../types";
import {
  selectElapsedMs,
  selectLineStatus,
  selectMutantCounts,
} from "../state/reducer";

export interface RunHistoryDrawerProps {
  runs: RunState[];
  activeRunId: string | null;
  compareMode: boolean;
  compareRunIds: [string | null, string | null];
  nowMs: number;
  onSelectRun: (runId: string) => void;
  onAssignCompareSlot: (slot: 0 | 1, runId: string) => void;
  onRefreshServerRuns: () => void;
}

export const RunHistoryDrawer: React.FC<RunHistoryDrawerProps> = ({
  runs,
  activeRunId,
  compareMode,
  compareRunIds,
  nowMs,
  onSelectRun,
  onAssignCompareSlot,
  onRefreshServerRuns,
}) => {
  const reversed = [...runs].reverse();

  return (
    <section
      aria-label="Run history"
      data-testid="run-history-drawer"
      className="bg-floor-panel border border-floor-border rounded-md p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2.5">
          <h2 className="font-mono text-sm font-bold tracking-wider text-slate-200 uppercase">
            RUN HISTORY ({runs.length})
          </h2>
          <span className="font-mono text-sm text-slate-400">
            GET /runs + live SSE + loaded fixtures
          </span>
        </div>

        <button
          type="button"
          data-testid="refresh-runs-btn"
          onClick={onRefreshServerRuns}
          className="font-mono text-sm px-3 py-1 rounded border border-floor-border bg-floor-elevated text-slate-200 hover:border-amber-400"
        >
          SYNC GET /runs
        </button>
      </div>

      {reversed.length === 0 ? (
        <div className="rounded border border-floor-border bg-floor-bg/60 p-4 font-mono text-sm text-slate-400 text-center">
          No runs recorded yet. Start an inspection (`andon run`) or replay a
          fixture.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3 max-h-[300px] overflow-auto pr-1">
          {reversed.map((run) => {
            const isSelected = run.runId === activeRunId;
            const status = selectLineStatus(run);
            const counts = selectMutantCounts(run);
            const elapsed = selectElapsedMs(run, nowMs);
            const inSlotA = compareRunIds[0] === run.runId;
            const inSlotB = compareRunIds[1] === run.runId;

            const statusCls =
              status === "SHIPPED"
                ? "bg-emerald-950 text-emerald-300 border-emerald-500/60"
                : status === "STOPPED" || status === "ESCALATED"
                  ? "bg-red-950 text-red-200 border-red-500/70"
                  : status === "UNVERIFIED"
                    ? "bg-amber-950 text-amber-200 border-amber-400/70"
                    : "bg-amber-950/60 text-amber-300 border-amber-500/50";

            return (
              <div
                key={run.runId}
                data-testid={`history-run-${run.runId}`}
                className={`rounded border p-3 flex flex-col justify-between gap-2 transition-colors ${
                  isSelected
                    ? "border-amber-400 bg-floor-elevated"
                    : "border-floor-border bg-floor-bg/80 hover:border-slate-600"
                }`}
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-1.5 font-mono text-sm">
                    <button
                      type="button"
                      onClick={() => onSelectRun(run.runId)}
                      className="font-bold text-white hover:text-amber-300 text-left"
                    >
                      {run.runId}
                    </button>
                    <span
                      className={`px-2 py-0.5 rounded border text-sm font-semibold ${statusCls}`}
                    >
                      {status}
                    </span>
                  </div>

                  <p className="text-sm text-slate-300 mt-1 line-clamp-1">
                    {run.task || run.repo || "Inspection run"}
                  </p>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-800/80 font-mono text-sm">
                  <div className="flex flex-wrap items-center gap-1.5 text-slate-300">
                    <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700">
                      {run.source.toUpperCase()}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700">
                      {run.inferenceMode.toUpperCase()}
                    </span>
                    {run.ultra !== null && (
                      <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700">
                        {run.ultra ? "ULTRA" : "STD"}
                      </span>
                    )}
                    <span className="text-emerald-300">{counts.killed}K</span>/
                    <span
                      className={
                        counts.survived > 0
                          ? "text-amber-300 font-bold"
                          : "text-slate-400"
                      }
                    >
                      {counts.survived}S
                    </span>
                    {elapsed !== null && (
                      <span className="text-slate-400">
                        • {(elapsed / 1000).toFixed(2)}s
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => onSelectRun(run.runId)}
                      className={`px-2 py-0.5 rounded border text-sm ${
                        isSelected
                          ? "border-amber-400 bg-amber-500/20 text-amber-200 font-semibold"
                          : "border-floor-border bg-floor-panel text-slate-300 hover:border-slate-500"
                      }`}
                    >
                      VIEW
                    </button>
                    {compareMode && (
                      <>
                        <button
                          type="button"
                          onClick={() => onAssignCompareSlot(0, run.runId)}
                          className={`px-2 py-0.5 rounded border text-sm ${
                            inSlotA
                              ? "border-amber-400 bg-amber-500 text-slate-950 font-bold"
                              : "border-floor-border bg-floor-panel text-slate-300"
                          }`}
                        >
                          A
                        </button>
                        <button
                          type="button"
                          onClick={() => onAssignCompareSlot(1, run.runId)}
                          className={`px-2 py-0.5 rounded border text-sm ${
                            inSlotB
                              ? "border-amber-400 bg-amber-500 text-slate-950 font-bold"
                              : "border-floor-border bg-floor-panel text-slate-300"
                          }`}
                        >
                          B
                        </button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
};
