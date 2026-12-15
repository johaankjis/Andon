import React from "react";
import { RunState, TicketStage } from "../types";
import {
  formatHonestCost,
  formatHonestOpenShare,
  selectElapsedMs,
  selectLineStatus,
  selectMutantCounts,
} from "../state/reducer";

export interface CompareViewProps {
  runs: RunState[];
  primaryRun: RunState | null;
  secondaryRun: RunState | null;
  nowMs: number;
  onSelectSlot: (slot: 0 | 1, runId: string) => void;
  onInspectRunOnFloor: (runId: string) => void;
  onLoadCompareFixture: () => void;
}

const STAGES: TicketStage[] = [
  "intake",
  "assembly",
  "inspection",
  "rework",
  "shipped",
];

const CompareLaneCard: React.FC<{
  slotLabel: string;
  run: RunState | null;
  nowMs: number;
  maxElapsedMs: number;
  onInspect: (runId: string) => void;
}> = ({ slotLabel, run, nowMs, maxElapsedMs, onInspect }) => {
  if (!run) {
    return (
      <div className="rounded border border-floor-border bg-floor-bg/70 p-4 font-mono text-sm text-slate-400">
        {slotLabel}: Select a run above or replay the Compare Pair fixture.
      </div>
    );
  }

  const status = selectLineStatus(run);
  const elapsedMs = selectElapsedMs(run, nowMs) ?? 0;
  const counts = selectMutantCounts(run);
  const cost = formatHonestCost(run);
  const openShare = formatHonestOpenShare(run);
  const timeBarPct =
    maxElapsedMs > 0 ? Math.min(100, (elapsedMs / maxElapsedMs) * 100) : 0;

  const statusCls =
    status === "SHIPPED"
      ? "border-emerald-500/80 bg-emerald-950/20"
      : status === "STOPPED" || status === "ESCALATED"
        ? "border-red-500/80 bg-red-950/25"
        : status === "UNVERIFIED"
          ? "border-amber-400/80 bg-amber-950/20"
          : "border-amber-500/60 bg-floor-bg/90";

  return (
    <div
      data-testid={`compare-lane-${run.runId}`}
      className={`rounded border p-4 space-y-3 transition-all ${statusCls}`}
    >
      {/* Lane Header & Elapsed Timer */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 font-mono text-sm">
          <span className="px-2 py-0.5 rounded bg-amber-500 text-slate-950 font-bold">
            {slotLabel}
          </span>
          <span className="font-bold text-white text-base">{run.runId}</span>
          <span
            className={`px-2 py-0.5 rounded border font-bold ${
              run.ultra
                ? "bg-amber-950/80 border-amber-400 text-amber-200"
                : "bg-slate-900 border-slate-600 text-slate-300"
            }`}
          >
            ULTRA: {run.ultra === null ? "—" : run.ultra ? "ON" : "OFF"}
          </span>
          <span className="px-2 py-0.5 rounded border border-floor-border bg-floor-elevated text-slate-200">
            MODE: {run.inferenceMode.toUpperCase()}
          </span>
          <span className="px-2 py-0.5 rounded border border-floor-border bg-floor-elevated text-slate-300">
            SOURCE: {run.source.toUpperCase()}
          </span>
          <span
            className={`px-2.5 py-0.5 rounded font-bold ${
              status === "SHIPPED"
                ? "bg-emerald-900 text-emerald-200"
                : status === "STOPPED" || status === "ESCALATED"
                  ? "bg-red-900 text-red-100"
                  : "bg-slate-800 text-amber-200"
            }`}
          >
            {status}
          </span>
        </div>

        <div className="flex items-center gap-3 font-mono">
          <div
            data-testid={`compare-timer-${run.runId}`}
            className="text-2xl font-bold text-white tracking-tight"
          >
            {(elapsedMs / 1000).toFixed(2)}s
          </div>
          <button
            type="button"
            onClick={() => onInspect(run.runId)}
            className="text-sm px-2.5 py-1 rounded border border-floor-border bg-floor-elevated text-slate-200 hover:border-amber-400"
          >
            FOCUS FLOOR
          </button>
        </div>
      </div>

      {/* Elapsed Progress Bar */}
      <div className="space-y-1">
        <div className="h-2.5 rounded-sm bg-slate-900 border border-slate-800 overflow-hidden">
          <div
            className={`h-full scent-bar-transition ${
              status === "STOPPED"
                ? "bg-red-500"
                : status === "SHIPPED"
                  ? "bg-emerald-500"
                  : "bg-amber-400"
            }`}
            style={{ width: `${timeBarPct.toFixed(1)}%` }}
          />
        </div>
      </div>

      {/* Stage Strip & Mutant Dots */}
      <div className="grid grid-cols-1 lg:grid-cols-[1fr_1.3fr] gap-3 items-center">
        <div className="flex flex-wrap items-center gap-1.5 font-mono text-sm">
          {STAGES.map((st) => {
            const active = run.stage === st;
            return (
              <span
                key={st}
                className={`px-2 py-0.5 rounded border ${
                  active
                    ? st === "rework"
                      ? "border-red-400 bg-red-950 text-red-200 font-bold"
                      : st === "shipped"
                        ? "border-emerald-400 bg-emerald-950 text-emerald-200 font-bold"
                        : "border-amber-400 bg-amber-950 text-amber-200 font-bold"
                    : "border-slate-800 bg-slate-900/60 text-slate-500"
                }`}
              >
                {st.toUpperCase()}
              </span>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 font-mono text-sm">
          <div className="flex flex-wrap gap-1.5">
            {run.mutantOrder.slice(0, 28).map((id) => {
              const m = run.mutantsById[id];
              if (!m) return null;
              const cls =
                m.status === "survived"
                  ? "bg-amber-400"
                  : m.status === "killed"
                    ? "bg-emerald-500"
                    : m.status === "proposed"
                      ? "bg-slate-400"
                      : "bg-slate-800 border border-slate-600";
              return (
                <span
                  key={id}
                  title={`${id}: ${m.status}`}
                  className={`inline-block w-3.5 h-3.5 rounded-full ${cls}`}
                />
              );
            })}
          </div>

          <div className="text-slate-300 shrink-0">
            GEN {run.currentGeneration} •{" "}
            <span className="text-emerald-300">{counts.killed} caught</span> •{" "}
            <span
              className={
                counts.survived > 0
                  ? "text-amber-300 font-bold"
                  : "text-slate-400"
              }
            >
              {counts.survived} survived
            </span>{" "}
            • cost {cost.value} • open {openShare.value}
          </div>
        </div>
      </div>
    </div>
  );
};

export const CompareView: React.FC<CompareViewProps> = ({
  runs,
  primaryRun,
  secondaryRun,
  nowMs,
  onSelectSlot,
  onInspectRunOnFloor,
  onLoadCompareFixture,
}) => {
  const elapsedA = selectElapsedMs(primaryRun, nowMs) ?? 0;
  const elapsedB = selectElapsedMs(secondaryRun, nowMs) ?? 0;
  const maxElapsedMs = Math.max(elapsedA, elapsedB, 100);

  const bothMeasuredLive =
    primaryRun !== null &&
    secondaryRun !== null &&
    primaryRun.source !== "fixture" &&
    secondaryRun.source !== "fixture" &&
    primaryRun.inferenceMode === "live" &&
    secondaryRun.inferenceMode === "live";

  return (
    <section
      aria-label="Compare two runs stacked"
      data-testid="compare-view"
      className="bg-floor-panel border border-amber-500/50 rounded-md p-4 space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-floor-border pb-3">
        <div>
          <h2 className="font-mono text-base font-bold tracking-wider text-amber-300 uppercase">
            STACKED RUN COMPARISON (?compare=1)
          </h2>
          <p
            data-testid="compare-honesty-banner"
            className="font-mono text-sm text-slate-300 mt-0.5"
          >
            {bothMeasuredLive
              ? "LIVE FIREWORKS COMPARISON — RECORDED WALL TIMERS FROM TWO RUN IDS"
              : "MOCK / FIXTURE TELEMETRY MODE — DRIVEN BY TWO RUN IDS (NO LIVE SPEEDUP OR COST BENCHMARK CLAIMS)"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono text-sm">
          <label className="flex items-center gap-1.5 text-slate-300">
            <span>LANE A:</span>
            <select
              aria-label="Compare lane A run"
              data-testid="compare-select-a"
              value={primaryRun?.runId ?? ""}
              onChange={(e) => onSelectSlot(0, e.target.value)}
              className="bg-floor-elevated border border-floor-border rounded px-2.5 py-1 text-slate-100"
            >
              <option value="">— select run —</option>
              {runs.map((r) => (
                <option key={r.runId} value={r.runId}>
                  {r.runId} (
                  {r.ultra ? "ULTRA:ON" : r.ultra === false ? "ULTRA:OFF" : "—"}{" "}
                  • {r.inferenceMode.toUpperCase()})
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-slate-300">
            <span>LANE B:</span>
            <select
              aria-label="Compare lane B run"
              data-testid="compare-select-b"
              value={secondaryRun?.runId ?? ""}
              onChange={(e) => onSelectSlot(1, e.target.value)}
              className="bg-floor-elevated border border-floor-border rounded px-2.5 py-1 text-slate-100"
            >
              <option value="">— select run —</option>
              {runs.map((r) => (
                <option key={r.runId} value={r.runId}>
                  {r.runId} (
                  {r.ultra ? "ULTRA:ON" : r.ultra === false ? "ULTRA:OFF" : "—"}{" "}
                  • {r.inferenceMode.toUpperCase()})
                </option>
              ))}
            </select>
          </label>

          <button
            type="button"
            data-testid="load-compare-fixture-btn"
            onClick={onLoadCompareFixture}
            className="px-3 py-1 rounded border border-amber-500/60 bg-amber-950/60 text-amber-200 hover:bg-amber-900/60 font-semibold"
          >
            REPLAY COMPARE FIXTURE
          </button>
        </div>
      </div>

      {/* Two Stacked Run Lanes */}
      <div className="space-y-3">
        <CompareLaneCard
          slotLabel="LANE A"
          run={primaryRun}
          nowMs={nowMs}
          maxElapsedMs={maxElapsedMs}
          onInspect={onInspectRunOnFloor}
        />
        <CompareLaneCard
          slotLabel="LANE B"
          run={secondaryRun}
          nowMs={nowMs}
          maxElapsedMs={maxElapsedMs}
          onInspect={onInspectRunOnFloor}
        />
      </div>
    </section>
  );
};
