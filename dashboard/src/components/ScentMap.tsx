import React, { useMemo, useState } from "react";
import { CodeRow, Mutant, RunState } from "../types";

export interface ScentMapProps {
  run: RunState | null;
}

interface LineTelemetry {
  survivors: Mutant[];
  killed: Mutant[];
  proposed: Mutant[];
}

export const ScentMap: React.FC<ScentMapProps> = ({ run }) => {
  const [expandedLineKey, setExpandedLineKey] = useState<string | null>(null);

  const telemetryByLine = useMemo(() => {
    const map = new Map<string, LineTelemetry>();
    if (!run) return map;

    for (const id of run.mutantOrder) {
      const m = run.mutantsById[id];
      if (!m || !m.file) continue;
      for (let line = m.line_start; line <= m.line_end; line += 1) {
        const key = `${m.file}:${line}`;
        let entry = map.get(key);
        if (!entry) {
          entry = { survivors: [], killed: [], proposed: [] };
          map.set(key, entry);
        }
        if (m.status === "survived") entry.survivors.push(m);
        else if (m.status === "killed") entry.killed.push(m);
        else if (m.status === "proposed") entry.proposed.push(m);
      }
    }
    return map;
  }, [run]);

  const uncoveredSet = useMemo(
    () => new Set(run?.uncoveredLines ?? []),
    [run?.uncoveredLines],
  );

  const groupedByFile = useMemo(() => {
    const groups: Array<{ file: string; rows: CodeRow[] }> = [];
    if (!run) return groups;
    for (const row of run.codeRows) {
      const last = groups[groups.length - 1];
      if (!last || last.file !== row.file) {
        groups.push({ file: row.file, rows: [row] });
      } else {
        last.rows.push(row);
      }
    }
    return groups;
  }, [run]);

  const maxScent = Math.max(1.0, run?.maxScent ?? 0.1);

  return (
    <section
      aria-label="Scent map diff heat overlay"
      data-testid="scent-map"
      className="bg-floor-panel border border-floor-border rounded-md flex flex-col min-h-[420px]"
    >
      <div className="px-4 py-3 border-b border-floor-border flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <h2 className="font-mono text-sm font-bold tracking-wider text-slate-200 uppercase">
            SCENT MAP // PHEROMONE DIFF
          </h2>
          {run && (
            <span className="font-mono text-sm text-slate-400">
              peak {run.maxScent.toFixed(2)}
            </span>
          )}
        </div>

        <div className="flex items-center gap-3 font-mono text-sm text-slate-300">
          <span className="flex items-center gap-1.5">
            <span className="inline-block w-3 h-3 rounded-sm bg-amber-500/25 border border-amber-500/50" />
            scent heat
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block w-3 h-3 rounded-sm bg-amber-500 border border-amber-300 animate-pulse" />
            survivor pulse
          </span>
        </div>
      </div>

      <div className="p-3 flex-1 overflow-auto max-h-[540px]">
        {!run ? (
          <div className="h-full min-h-[280px] flex flex-col items-center justify-center text-center p-6 font-mono text-sm text-slate-400">
            <p className="text-base text-slate-300 font-semibold mb-1">
              NO DIFF LOADED ON STATION
            </p>
            <p>
              Connect `andon serve` on `:8787` or press{" "}
              <span className="text-amber-300">REPLAY FIXTURE</span> above to
              inspect changed hunks and live pheromone concentration.
            </p>
          </div>
        ) : groupedByFile.length === 0 ? (
          <div className="h-full min-h-[240px] flex flex-col items-center justify-center text-center p-6 font-mono text-sm text-slate-400">
            <p className="text-slate-200 font-semibold mb-1">
              WAITING FOR DIFF HUNKS ({run.runId})
            </p>
            <p>
              {run.needsHydration
                ? "Fetching changed hunks from GET /runs/{id}..."
                : "No changed lines reported for this run."}
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {groupedByFile.map((group) => (
              <div
                key={group.file}
                className="border border-floor-border rounded overflow-hidden bg-floor-bg/80"
              >
                <div className="px-3 py-2 bg-floor-elevated border-b border-floor-border flex items-center justify-between font-mono text-sm">
                  <span className="font-semibold text-slate-200">
                    {group.file}
                  </span>
                  <span className="text-slate-400">
                    {group.rows.length} lines
                  </span>
                </div>

                <div className="divide-y divide-slate-800/60">
                  {group.rows.map((row, idx) => {
                    const prevLine =
                      idx > 0 ? group.rows[idx - 1].line : row.line - 1;
                    const hasLineBreak = idx > 0 && row.line > prevLine + 1;
                    const scent = run.scentByLine[row.key] ?? 0;
                    const normalizedHeat = Math.min(1, scent / maxScent);
                    const heatAlpha =
                      scent <= 0.001
                        ? 0
                        : Math.min(0.42, 0.04 + normalizedHeat * 0.38);

                    const telemetry = telemetryByLine.get(row.key);
                    const survivorCount = telemetry?.survivors.length ?? 0;
                    const killedCount = telemetry?.killed.length ?? 0;
                    const hasSurvivors = survivorCount > 0;
                    const isUncovered = uncoveredSet.has(row.key);
                    const hasDetails =
                      survivorCount > 0 ||
                      killedCount > 0 ||
                      (telemetry?.proposed.length ?? 0) > 0;
                    const isExpanded = expandedLineKey === row.key;

                    return (
                      <React.Fragment key={row.key}>
                        {hasLineBreak && (
                          <div className="px-3 py-1 bg-slate-900/70 font-mono text-sm text-slate-500">
                            ⋯ hunk boundary (lines {prevLine + 1}–{row.line - 1}{" "}
                            unchanged)
                          </div>
                        )}
                        <div
                          data-testid={`scent-row-${row.key}`}
                          data-survivor-line={hasSurvivors ? "true" : "false"}
                          data-scent={scent.toFixed(3)}
                          style={{
                            backgroundColor:
                              heatAlpha > 0
                                ? `rgba(245, 158, 11, ${heatAlpha.toFixed(3)})`
                                : undefined,
                          }}
                          onClick={() => {
                            if (hasDetails) {
                              setExpandedLineKey(isExpanded ? null : row.key);
                            }
                          }}
                          className={`scent-row-transition px-3 py-1.5 flex items-start gap-3 font-mono text-sm ${
                            hasDetails
                              ? "cursor-pointer hover:brightness-110"
                              : ""
                          } ${
                            hasSurvivors
                              ? "border-l-4 border-l-amber-400 animate-survivor-pulse"
                              : isUncovered
                                ? "border-l-4 border-l-amber-300/80 bg-amber-950/25"
                                : "border-l-4 border-l-transparent"
                          }`}
                        >
                          {/* Line Number */}
                          <span className="w-9 shrink-0 text-right text-slate-400 select-none">
                            {row.line}
                          </span>

                          {/* Scent Bar + Value */}
                          <div className="w-24 shrink-0 flex items-center gap-1.5 pt-0.5 select-none">
                            <div className="w-12 h-2.5 bg-slate-900/90 rounded-sm overflow-hidden border border-slate-800">
                              <div
                                className={`h-full scent-bar-transition ${
                                  hasSurvivors
                                    ? "bg-amber-400"
                                    : scent > 0.25
                                      ? "bg-amber-500/80"
                                      : "bg-slate-500/60"
                                }`}
                                style={{
                                  width: `${Math.round(Math.min(100, normalizedHeat * 100))}%`,
                                }}
                              />
                            </div>
                            <span
                              className={`text-sm ${
                                hasSurvivors
                                  ? "text-amber-200 font-bold"
                                  : scent > 0.25
                                    ? "text-amber-300"
                                    : "text-slate-400"
                              }`}
                            >
                              {scent.toFixed(2)}
                            </span>
                          </div>

                          {/* Source Code Line */}
                          <pre className="flex-1 whitespace-pre-wrap break-all text-slate-100 font-mono text-sm">
                            {row.text || " "}
                          </pre>

                          {/* Survivor / Killed / Uncovered Pills */}
                          <div className="shrink-0 flex items-center gap-1.5">
                            {isUncovered && (
                              <span className="px-2 py-0.5 rounded bg-amber-950 border border-amber-400 text-amber-200 font-bold text-sm">
                                UNCOVERED
                              </span>
                            )}
                            {hasSurvivors && (
                              <span className="px-2 py-0.5 rounded bg-amber-500 text-slate-950 font-bold text-sm">
                                {survivorCount} SURVIVED
                              </span>
                            )}
                            {!hasSurvivors && killedCount > 0 && (
                              <span className="px-2 py-0.5 rounded bg-emerald-950/90 border border-emerald-600/60 text-emerald-300 text-sm">
                                {killedCount} KILLED
                              </span>
                            )}
                          </div>
                        </div>

                        {isExpanded && telemetry && (
                          <div className="px-4 py-3 bg-slate-950/95 border-l-4 border-l-amber-500 space-y-2 font-mono text-sm">
                            <div className="text-slate-300 font-semibold">
                              ATTACKS ON {row.key}
                            </div>
                            {[
                              ...telemetry.survivors,
                              ...telemetry.killed,
                              ...telemetry.proposed,
                            ].map((m) => (
                              <div
                                key={m.id}
                                className="rounded border border-floor-border bg-floor-panel p-2.5 space-y-1"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-bold text-white">
                                    {m.id} • GEN {m.generation} •{" "}
                                    {m.style.toUpperCase()}
                                    {m.parent_ids.length > 0
                                      ? ` • BRED (${m.parent_ids.join(", ")})`
                                      : ""}
                                  </span>
                                  <span
                                    className={`px-2 py-0.5 rounded font-bold text-sm ${
                                      m.status === "survived"
                                        ? "bg-amber-500 text-slate-950"
                                        : m.status === "killed"
                                          ? "bg-emerald-900 text-emerald-200"
                                          : "bg-slate-800 text-slate-300"
                                    }`}
                                  >
                                    {m.status.toUpperCase()}
                                  </span>
                                </div>
                                <p className="text-slate-300 font-sans text-sm">
                                  {m.rationale}
                                </p>
                                <div className="grid grid-cols-1 gap-1 pt-1 text-sm">
                                  <div className="bg-red-950/40 border border-red-900/50 rounded px-2 py-1 text-red-200 whitespace-pre-wrap">
                                    - {m.original.trimEnd()}
                                  </div>
                                  <div className="bg-amber-950/40 border border-amber-800/50 rounded px-2 py-1 text-amber-200 whitespace-pre-wrap">
                                    + {m.replacement.trimEnd()}
                                  </div>
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </React.Fragment>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
};
