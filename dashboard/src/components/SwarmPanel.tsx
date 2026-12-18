import React, { useMemo, useState } from "react";
import { ATTACK_STYLES, Mutant, RunState } from "../types";
import {
  describeRejection,
  selectLineage,
  selectMutantCounts,
  selectRejectionCounts,
} from "../state/reducer";

export interface SwarmPanelProps {
  run: RunState | null;
}

function dotClasses(mutant: Mutant, isSelected: boolean): string {
  const ring = isSelected ? "ring-2 ring-white scale-110 z-10" : "";
  const bredOutline =
    mutant.parent_ids.length > 0 ? "rounded-sm" : "rounded-full";

  switch (mutant.status) {
    case "survived":
      return `${bredOutline} bg-amber-400 border-2 border-amber-200 animate-survivor-pulse ${ring}`;
    case "killed":
      return `${bredOutline} bg-emerald-500 border border-emerald-300 ${ring}`;
    case "proposed":
      return `${bredOutline} bg-slate-400 border border-slate-200 animate-pulse ${ring}`;
    case "invalid":
    case "equivalent":
    case "error":
    default:
      if (describeRejection(mutant)?.kind === "duplicate") {
        return `${bredOutline} bg-transparent border-2 border-dashed border-sky-500 ${ring}`;
      }
      if (describeRejection(mutant)?.kind === "truncated") {
        return `${bredOutline} bg-transparent border-2 border-rose-500 ${ring}`;
      }
      return `${bredOutline} bg-slate-800 border border-slate-600 opacity-50 ${ring}`;
  }
}

function outcomeLabel(mutant: Mutant | null): string {
  if (!mutant) return "Scheduled";
  const rejection = describeRejection(mutant);
  if (rejection) return rejection.label;
  if (mutant.status === "survived") return "Survived the tests";
  if (mutant.status === "killed") return "Caught by the tests";
  return "Awaiting verdict";
}

function outcomeColor(mutant: Mutant | null): string {
  if (mutant?.status === "survived") return "text-amber-300";
  if (mutant?.status === "killed") return "text-emerald-300";
  return "text-slate-300";
}

export const SwarmPanel: React.FC<SwarmPanelProps> = ({ run }) => {
  const [selectedMutantId, setSelectedMutantId] = useState<string | null>(null);
  const counts = useMemo(() => selectMutantCounts(run), [run]);

  const rejections = useMemo(() => selectRejectionCounts(run), [run]);
  const lineage = useMemo(() => selectLineage(run), [run]);

  const orderedMutants = useMemo(() => {
    if (!run) return [];
    return run.mutantOrder
      .map((id) => run.mutantsById[id])
      .filter((m): m is Mutant => Boolean(m));
  }, [run]);

  const inspectedMutant = useMemo(() => {
    if (!run || orderedMutants.length === 0) return null;
    if (selectedMutantId && run.mutantsById[selectedMutantId]) {
      return run.mutantsById[selectedMutantId];
    }
    // Default to latest survivor, otherwise latest mutant
    for (let i = orderedMutants.length - 1; i >= 0; i -= 1) {
      if (orderedMutants[i].status === "survived") {
        return orderedMutants[i];
      }
    }
    return orderedMutants[orderedMutants.length - 1];
  }, [run, orderedMutants, selectedMutantId]);

  const inspectedRejection = inspectedMutant
    ? describeRejection(inspectedMutant)
    : null;

  const specialistEntries = useMemo(() => {
    const weights = run?.specialistWeights ?? {};
    const styles = Array.from(
      new Set([...ATTACK_STYLES, ...Object.keys(weights)]),
    );
    const total = styles.reduce((acc, s) => acc + (weights[s] ?? 0), 0) || 1;
    return styles.map((style) => {
      const raw = weights[style] ?? 1 / styles.length;
      const pct = (raw / total) * 100;
      return { style, weight: raw, pct };
    });
  }, [run?.specialistWeights]);

  const maxWeightPct = Math.max(25, ...specialistEntries.map((e) => e.pct));

  const generationList = useMemo(() => {
    if (!run) return [];
    return Object.values(run.generations).sort(
      (a, b) => a.generation - b.generation,
    );
  }, [run]);

  return (
    <section
      aria-label="Swarm attacks and specialist weights"
      data-testid="swarm-panel"
      className="bg-floor-panel border border-floor-border rounded-md flex flex-col min-h-[420px]"
    >
      {/* Header & Generation Counter */}
      <div className="px-4 py-3 border-b border-floor-border flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <h2 className="font-mono text-sm font-bold tracking-wider text-slate-200 uppercase">
            SWARM // ATTACK MATRIX
          </h2>
          <span
            data-testid="generation-counter"
            className="font-mono text-sm font-bold px-2.5 py-0.5 rounded bg-floor-elevated border border-amber-500/40 text-amber-300"
          >
            GEN {run ? run.currentGeneration : 0}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-sm">
          <span className="flex items-center gap-1.5 text-slate-300">
            <span className="w-3 h-3 rounded-full bg-slate-400 inline-block" />
            proposed ({counts.proposed})
          </span>
          <span className="flex items-center gap-1.5 text-emerald-300">
            <span className="w-3 h-3 rounded-full bg-emerald-500 inline-block" />
            killed ({counts.killed})
          </span>
          <span className="flex items-center gap-1.5 text-amber-300 font-semibold">
            <span className="w-3 h-3 rounded-full bg-amber-400 inline-block" />
            survived ({counts.survived})
          </span>
          <span className="flex items-center gap-1.5 text-slate-400">
            <span className="w-3 h-3 rounded-full bg-slate-800 border border-slate-600 inline-block" />
            rejected ({counts.rejected})
          </span>
        </div>
      </div>

      <div className="p-4 flex-1 flex flex-col justify-between gap-4">
        {/* Generation Wave Strip */}
        {generationList.length > 0 && (
          <div className="flex flex-wrap gap-2 font-mono text-sm">
            {generationList.map((g) => (
              <div
                key={g.generation}
                className={`px-2.5 py-1 rounded border ${
                  run?.currentGeneration === g.generation && !g.finished
                    ? "border-amber-400 bg-amber-950/40 text-amber-200"
                    : "border-floor-border bg-floor-elevated text-slate-300"
                }`}
              >
                <span className="font-bold">G{g.generation}</span>
                <span className="text-slate-400">
                  {" "}
                  pop {g.population || "—"}
                </span>
                {g.finished && (
                  <span>
                    {" "}
                    • <span className="text-emerald-300">
                      {g.killed}K
                    </span> /{" "}
                    <span
                      className={
                        g.survived > 0
                          ? "text-amber-300 font-bold"
                          : "text-slate-400"
                      }
                    >
                      {g.survived}S
                    </span>
                    {g.wallMs !== null
                      ? ` • ${(g.wallMs / 1000).toFixed(2)}s`
                      : ""}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Live Attack Dots */}
        <div>
          <div className="flex items-center justify-between font-mono text-sm text-slate-400 mb-2">
            <span>LIVE ATTACK POPULATION ({orderedMutants.length})</span>
            <span>square = bred from survivor</span>
          </div>

          {orderedMutants.length === 0 ? (
            <div className="rounded border border-floor-border bg-floor-bg/60 p-5 text-center font-mono text-sm text-slate-400">
              {run
                ? "No mutants proposed yet for this run."
                : "Standby — attack dots appear live as each generation spawns."}
            </div>
          ) : (
            <div
              data-testid="swarm-dots-grid"
              className="rounded border border-floor-border bg-floor-bg/80 p-3 flex flex-wrap gap-2"
            >
              {orderedMutants.map((m) => {
                const isSelected = inspectedMutant?.id === m.id;
                return (
                  <button
                    key={m.id}
                    type="button"
                    data-testid={`mutant-dot-${m.id}`}
                    data-mutant-status={m.status}
                    onClick={() => setSelectedMutantId(m.id)}
                    title={`${m.id} (G${m.generation} ${m.style}): ${outcomeLabel(m)}`}
                    aria-label={`Mutant ${m.id} status ${m.status}`}
                    className={`w-5 h-5 transition-transform duration-150 focus:outline-none ${dotClasses(
                      m,
                      isSelected,
                    )}`}
                  />
                );
              })}
            </div>
          )}
        </div>

        {counts.rejected > 0 && (
          <div
            data-testid="rejection-breakdown"
            className="flex flex-wrap gap-x-4 gap-y-1 font-mono text-sm text-slate-300"
          >
            <span className="text-slate-400">Never reached a verdict:</span>
            {rejections.duplicate > 0 && (
              <span className="text-sky-300">
                {rejections.duplicate} duplicate
              </span>
            )}
            {rejections.truncated > 0 && (
              <span className="text-rose-300">
                {rejections.truncated} truncated
              </span>
            )}
            {rejections.equivalent > 0 && (
              <span>{rejections.equivalent} equivalent</span>
            )}
            {rejections.failed > 0 && <span>{rejections.failed} failed</span>}
          </div>
        )}

        {lineage.length > 0 && (
          <div
            data-testid="lineage"
            className="rounded border border-floor-border bg-floor-bg/60 p-3 text-sm"
          >
            <h3 className="font-mono font-bold text-slate-200">ANCESTRY</h3>
            <p className="text-slate-300 mb-2">
              Mutations that survive become parents. The next generation varies
              one survivor or combines two.
            </p>
            <ul className="space-y-1.5 font-mono max-h-48 overflow-y-auto">
              {lineage.map(({ id, parentIds, mutant }) => (
                <li
                  key={id}
                  data-testid={`lineage-${id}`}
                  className="flex flex-wrap items-center gap-x-2 gap-y-1"
                >
                  {parentIds.map((parentId, index) => (
                    <React.Fragment key={parentId}>
                      {index > 0 && <span className="text-slate-400">+</span>}
                      <button
                        type="button"
                        onClick={() => setSelectedMutantId(parentId)}
                        className="text-amber-300 underline underline-offset-2"
                      >
                        {parentId}
                      </button>
                    </React.Fragment>
                  ))}
                  <span aria-label="produced" className="text-slate-400">
                    →
                  </span>
                  {mutant ? (
                    <button
                      type="button"
                      onClick={() => setSelectedMutantId(id)}
                      className="text-white underline underline-offset-2"
                    >
                      {id}
                    </button>
                  ) : (
                    <span className="text-white">{id}</span>
                  )}
                  <span className="text-slate-400">
                    {parentIds.length > 1 ? "crossover" : "variation"}
                  </span>
                  <span className={outcomeColor(mutant)}>
                    {outcomeLabel(mutant)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Selected / Latest Survivor Spotlight */}
        {inspectedMutant && (
          <div
            data-testid="mutant-spotlight"
            className={`rounded border p-3 font-mono text-sm space-y-1.5 ${
              inspectedMutant.status === "survived"
                ? "border-amber-500/70 bg-amber-950/20"
                : "border-floor-border bg-floor-elevated/80"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-white">
                {inspectedMutant.id} • GEN {inspectedMutant.generation} •{" "}
                {inspectedMutant.style.toUpperCase()}
                {inspectedMutant.parent_ids.length > 0
                  ? ` • BRED FROM ${inspectedMutant.parent_ids.join(" + ")}`
                  : ""}
              </span>
              <span
                className={`px-2 py-0.5 rounded font-bold text-sm ${
                  inspectedMutant.status === "survived"
                    ? "bg-amber-400 text-slate-950"
                    : inspectedMutant.status === "killed"
                      ? "bg-emerald-900 text-emerald-200"
                      : "bg-slate-800 text-slate-300"
                }`}
              >
                {inspectedRejection
                  ? inspectedRejection.kind.toUpperCase()
                  : inspectedMutant.status.toUpperCase()}
              </span>
            </div>

            {inspectedRejection && (
              <div className="text-slate-200">{inspectedRejection.label}</div>
            )}

            {inspectedMutant.file && (
              <div className="text-slate-300">
                {inspectedMutant.file}:{inspectedMutant.line_start}
                {inspectedMutant.line_end > inspectedMutant.line_start
                  ? `–${inspectedMutant.line_end}`
                  : ""}
              </div>
            )}

            {inspectedMutant.rationale && (
              <p className="font-sans text-sm text-slate-200">
                {inspectedMutant.rationale}
              </p>
            )}

            {inspectedMutant.status === "killed" &&
              inspectedMutant.killed_by.length > 0 && (
                <div className="text-emerald-300 text-sm truncate">
                  Caught by: {inspectedMutant.killed_by[0]}
                </div>
              )}
          </div>
        )}

        {/* Specialist Weights Bar Chart */}
        <div data-testid="specialist-weights-chart" className="pt-1">
          <div className="flex items-center justify-between font-mono text-sm text-slate-300 mb-2">
            <span className="font-bold uppercase">
              SPECIALIST POPULATION WEIGHTS
            </span>
            <span className="text-slate-400">
              emergent survival reweighting
            </span>
          </div>

          <div className="space-y-2">
            {specialistEntries.map((entry) => {
              const barWidth = Math.min(100, (entry.pct / maxWeightPct) * 100);
              const elevated = entry.pct > 100 / ATTACK_STYLES.length + 2.5;

              return (
                <div
                  key={entry.style}
                  data-testid={`specialist-bar-${entry.style}`}
                  className="grid grid-cols-[110px_1fr_62px] items-center gap-2.5 font-mono text-sm"
                >
                  <span
                    className={
                      elevated ? "text-amber-200 font-bold" : "text-slate-300"
                    }
                  >
                    {entry.style}
                  </span>
                  <div className="h-3 bg-floor-bg rounded-sm border border-floor-border overflow-hidden">
                    <div
                      className={`h-full scent-bar-transition ${
                        elevated ? "bg-amber-400" : "bg-slate-500"
                      }`}
                      style={{ width: `${barWidth.toFixed(1)}%` }}
                    />
                  </div>
                  <span
                    className={`text-right ${
                      elevated
                        ? "text-amber-300 font-semibold"
                        : "text-slate-400"
                    }`}
                  >
                    {entry.pct.toFixed(1)}%
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
};
