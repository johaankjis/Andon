import React from "react";
import { RunState, TicketStage } from "../types";
import { selectElapsedMs } from "../state/reducer";

export interface FactoryLineProps {
  run: RunState | null;
  nowMs: number;
}

const CONVEYOR_STAGES: Array<{ id: TicketStage; label: string; code: string }> =
  [
    { id: "intake", label: "INTAKE", code: "01" },
    { id: "assembly", label: "ASSEMBLY", code: "02" },
    { id: "inspection", label: "INSPECTION", code: "03" },
    { id: "rework", label: "REWORK", code: "04" },
    { id: "shipped", label: "SHIPPED", code: "05" },
  ];

export const FactoryLine: React.FC<FactoryLineProps> = ({ run, nowMs }) => {
  const activeStage: TicketStage | null = run ? run.stage : null;
  const activeIdx = activeStage
    ? CONVEYOR_STAGES.findIndex((s) => s.id === activeStage)
    : -1;
  const isEscalated =
    activeStage === "escalated" || run?.verdict === "escalate";
  const isUnverified = run?.verdict === "unverified";
  const elapsedMs = selectElapsedMs(run, nowMs);

  return (
    <section
      aria-label="Factory conveyor line"
      data-testid="factory-line"
      className="bg-floor-panel border border-floor-border rounded-md p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-3">
          <h2 className="font-mono text-sm font-bold tracking-wider text-slate-300 uppercase">
            FACTORY LINE CONVEYOR
          </h2>
          {run && (
            <span className="font-mono text-sm text-slate-400">
              RUN <strong className="text-slate-200">{run.runId}</strong>
              {run.repo ? ` • ${run.repo}` : ""}
              {run.base ? ` @ ${run.base}` : ""}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 font-mono text-sm">
          {run && (
            <>
              <span className="px-2.5 py-0.5 rounded bg-floor-elevated border border-floor-border text-slate-200">
                ROUND {run.round}
              </span>
              {elapsedMs !== null && (
                <span className="px-2.5 py-0.5 rounded bg-floor-elevated border border-floor-border text-slate-200">
                  ELAPSED {(elapsedMs / 1000).toFixed(2)}s
                </span>
              )}
              {run.seqGapCount > 0 && (
                <span
                  title="Tolerated SSE sequence gaps"
                  className="px-2.5 py-0.5 rounded bg-amber-950/60 border border-amber-500/40 text-amber-200"
                >
                  SEQ GAPS: {run.seqGapCount}
                </span>
              )}
            </>
          )}
          {isEscalated && (
            <span className="px-3 py-0.5 rounded bg-red-950 border border-red-500 text-red-200 font-bold">
              ESCALATED TO HUMAN OPERATOR
            </span>
          )}
          {isUnverified && (
            <span className="px-3 py-0.5 rounded bg-amber-950 border border-amber-400 text-amber-200 font-bold">
              UNVERIFIED RECEIPT — GATE HELD
            </span>
          )}
        </div>
      </div>

      {/* 5-Station Conveyor Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {CONVEYOR_STAGES.map((station, idx) => {
          const isHere = run !== null && station.id === activeStage;
          const isPassed =
            run !== null &&
            !isEscalated &&
            activeIdx > idx &&
            !(
              station.id === "rework" &&
              activeStage === "shipped" &&
              !run.cordPulled
            );

          let borderClass = "border-floor-border bg-floor-bg/60";
          let headerTextClass = "text-slate-400";

          if (isHere) {
            if (station.id === "rework") {
              borderClass =
                "border-red-500 bg-red-950/40 shadow-[0_0_20px_rgba(220,38,38,0.22)]";
              headerTextClass = "text-red-300";
            } else if (station.id === "shipped") {
              borderClass =
                "border-emerald-500 bg-emerald-950/35 shadow-[0_0_20px_rgba(16,185,129,0.2)]";
              headerTextClass = "text-emerald-300";
            } else if (isUnverified) {
              borderClass = "border-amber-400 bg-amber-950/35";
              headerTextClass = "text-amber-200";
            } else {
              borderClass =
                "border-amber-500 bg-amber-950/30 shadow-[0_0_18px_rgba(245,158,11,0.18)]";
              headerTextClass = "text-amber-300";
            }
          } else if (isPassed) {
            borderClass = "border-emerald-800/50 bg-emerald-950/10";
            headerTextClass = "text-emerald-400/80";
          }

          return (
            <div
              key={station.id}
              data-testid={`stage-${station.id}`}
              data-active={isHere ? "true" : "false"}
              className={`relative rounded border p-3 min-h-[104px] flex flex-col justify-between transition-all duration-300 ${borderClass}`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-mono text-sm font-bold">
                  <span className="text-slate-500">{station.code}</span>
                  <span className={headerTextClass}>{station.label}</span>
                </div>
                {idx < CONVEYOR_STAGES.length - 1 && (
                  <span className="hidden lg:inline font-mono text-sm text-slate-500">
                    ─▶
                  </span>
                )}
              </div>

              {isHere && run ? (
                <div
                  data-testid="active-ticket-card"
                  className="mt-2 rounded bg-floor-elevated/95 border border-slate-700/80 p-2.5 transition-all duration-300"
                >
                  <div className="flex items-center justify-between gap-2 font-mono text-sm">
                    <span
                      className="font-bold text-white truncate min-w-0"
                      title={run.ticketId}
                    >
                      {run.ticketId}
                    </span>
                    <span
                      className={`px-1.5 py-0.5 rounded font-semibold text-sm ${
                        station.id === "rework"
                          ? "bg-red-900/80 text-red-100"
                          : station.id === "shipped"
                            ? "bg-emerald-900/80 text-emerald-100"
                            : isUnverified
                              ? "bg-amber-900/80 text-amber-100"
                              : "bg-amber-500/20 text-amber-200"
                      }`}
                    >
                      {isUnverified
                        ? "UNVERIFIED"
                        : station.id === "inspection" &&
                            run.currentGeneration > 0
                          ? `GEN ${run.currentGeneration}`
                          : station.label}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-slate-300 line-clamp-2">
                    {run.task || run.repo || "Inspecting agent change"}
                  </p>
                </div>
              ) : (
                <div className="mt-2 font-mono text-sm text-slate-500">
                  {isPassed ? "CLEARED" : "STANDBY"}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
};
