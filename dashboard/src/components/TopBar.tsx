import React from "react";
import { ConnectionState, LineStatus, RunState } from "../types";
import { FixtureScenarioId, FIXTURE_SCENARIOS } from "../fixtures/demoFixtures";

export interface TopBarProps {
  activeRun: RunState | null;
  lineStatus: LineStatus;
  cordAlertActive: boolean;
  connectionState: ConnectionState;
  modeSource: "server" | "fixture";
  fixturePlaying: boolean;
  fixtureScenario: FixtureScenarioId;
  fixtureSpeed: number;
  fixtureProgress: { current: number; total: number };
  compareMode: boolean;
  historyOpen: boolean;
  runCount: number;
  liveEventPendingInBackground: boolean;
  muted: boolean;
  onToggleMute: () => void;
  onToggleCompare: () => void;
  onToggleHistory: () => void;
  onSwitchToServer: () => void;
  onStartFixture: (scenario?: FixtureScenarioId) => void;
  onToggleFixturePause: () => void;
  onStepFixture: () => void;
  onChangeFixtureScenario: (scenario: FixtureScenarioId) => void;
  onChangeFixtureSpeed: (speed: number) => void;
  onReconnectServer: () => void;
}

function statusPillClasses(status: LineStatus, barIsRed: boolean): string {
  if (barIsRed) {
    return "bg-red-950/90 text-amber-300 border-amber-400/80 shadow-sm";
  }
  switch (status) {
    case "SHIPPED":
      return "bg-emerald-950/80 text-emerald-300 border-emerald-500/60";
    case "RUNNING":
      return "bg-amber-950/70 text-amber-300 border-amber-500/60";
    case "UNVERIFIED":
      return "bg-amber-950/60 text-amber-200 border-amber-400/60";
    case "ESCALATED":
    case "STOPPED":
      return "bg-red-950/90 text-red-200 border-red-500/80";
    case "IDLE":
    default:
      return "bg-slate-900 text-slate-300 border-slate-700";
  }
}

export const TopBar: React.FC<TopBarProps> = ({
  activeRun,
  lineStatus,
  cordAlertActive,
  connectionState,
  modeSource,
  fixturePlaying,
  fixtureScenario,
  fixtureSpeed,
  fixtureProgress,
  compareMode,
  historyOpen,
  runCount,
  liveEventPendingInBackground,
  muted,
  onToggleMute,
  onToggleCompare,
  onToggleHistory,
  onSwitchToServer,
  onStartFixture,
  onToggleFixturePause,
  onStepFixture,
  onChangeFixtureScenario,
  onChangeFixtureSpeed,
  onReconnectServer,
}) => {
  const barIsRed =
    cordAlertActive || lineStatus === "STOPPED" || lineStatus === "ESCALATED";

  const ultraLabel =
    activeRun?.ultra === true ? "ON" : activeRun?.ultra === false ? "OFF" : "—";

  const inferenceLabel =
    activeRun?.inferenceMode === "live"
      ? "LIVE FIREWORKS"
      : activeRun?.inferenceMode === "mock"
        ? "MOCK"
        : "—";

  const sourceLabel =
    modeSource === "fixture" || activeRun?.source === "fixture"
      ? "LOCAL FIXTURE"
      : activeRun?.recorded
        ? "RECORDED REPLAY"
        : activeRun?.source === "history"
          ? "SERVER HISTORY"
          : "LIVE SSE";

  const sseBadge =
    connectionState === "connected"
      ? { label: "SSE: LIVE", dot: "bg-emerald-400", text: "text-emerald-200" }
      : connectionState === "connecting" || connectionState === "reconnecting"
        ? {
            label: "SSE: CONNECTING",
            dot: "bg-amber-400 animate-pulse",
            text: "text-amber-200",
          }
        : {
            label: "SSE: OFFLINE",
            dot: "bg-slate-500",
            text: "text-slate-300",
          };

  return (
    <header
      data-testid="top-bar"
      data-cord-pulled={barIsRed ? "true" : "false"}
      className={`border-b transition-colors duration-300 ${
        barIsRed
          ? "bg-gradient-to-r from-red-950 via-red-900 to-red-950 border-red-500 shadow-[0_4px_24px_rgba(220,38,38,0.35)]"
          : "bg-floor-panel/95 border-floor-border"
      }`}
    >
      {/* Primary Industrial Status Row */}
      <div className="max-w-[1680px] mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          {/* Station Brand */}
          <div className="flex items-center gap-2.5 pr-2">
            <span
              className={`inline-block w-3 h-3 rounded-sm ${
                barIsRed
                  ? "bg-amber-400 animate-ping"
                  : lineStatus === "SHIPPED"
                    ? "bg-emerald-400"
                    : lineStatus === "RUNNING"
                      ? "bg-amber-400 animate-pulse"
                      : "bg-slate-500"
              }`}
            />
            <span className="font-mono font-bold tracking-widest text-lg text-white">
              ANDON
            </span>
            <span
              className={`font-mono text-sm px-2 py-0.5 rounded border ${
                barIsRed
                  ? "border-red-400/60 bg-red-950/70 text-red-100"
                  : "border-floor-border bg-floor-elevated text-slate-300"
              }`}
            >
              STATION 01
            </span>
          </div>

          {/* Line Status */}
          <div
            className={`font-mono text-sm font-semibold px-3 py-1 rounded border flex items-center gap-2 ${statusPillClasses(
              lineStatus,
              barIsRed,
            )}`}
          >
            <span className="opacity-80">LINE STATUS:</span>
            <span
              data-testid="line-status-value"
              className="tracking-wider font-bold"
            >
              {lineStatus}
            </span>
          </div>

          {/* Ultra-fast Indicator */}
          <div
            className={`font-mono text-sm px-3 py-1 rounded border ${
              barIsRed
                ? "bg-red-950/80 border-red-400/60 text-white"
                : activeRun?.ultra === true
                  ? "bg-amber-950/50 border-amber-500/50 text-amber-200"
                  : "bg-floor-elevated border-floor-border text-slate-300"
            }`}
          >
            <span className="opacity-75">ULTRA: </span>
            <span data-testid="ultra-badge-value" className="font-bold">
              {ultraLabel}
            </span>
          </div>

          {/* Inference Mode Label */}
          <div
            data-testid="inference-mode-badge"
            className={`font-mono text-sm px-3 py-1 rounded border ${
              barIsRed
                ? "bg-red-950/80 border-red-400/60 text-red-100"
                : activeRun?.inferenceMode === "live"
                  ? "bg-emerald-950/50 border-emerald-500/50 text-emerald-200"
                  : "bg-floor-elevated border-floor-border text-slate-300"
            }`}
          >
            <span className="opacity-75">MODE: </span>
            <span className="font-semibold">{inferenceLabel}</span>
          </div>

          {/* Data Source & SSE Connection */}
          <div
            data-testid="source-mode-badge"
            className={`font-mono text-sm px-3 py-1 rounded border flex items-center gap-2 ${
              barIsRed
                ? "bg-red-950/80 border-red-400/60 text-red-100"
                : "bg-floor-elevated border-floor-border text-slate-200"
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${sseBadge.dot}`} />
            <span>{sourceLabel}</span>
            <span className={`opacity-80 ${sseBadge.text}`}>
              ({sseBadge.label})
            </span>
          </div>
        </div>

        {/* Right Controls: Live/Fixture Transition, Compare, History, Corner Alarm Mute */}
        <div className="flex flex-wrap items-center gap-2">
          {liveEventPendingInBackground && modeSource === "fixture" && (
            <button
              type="button"
              onClick={onSwitchToServer}
              className="font-mono text-sm px-3 py-1.5 rounded border border-emerald-400 bg-emerald-950 text-emerald-200 font-semibold animate-pulse hover:bg-emerald-900"
            >
              LIVE RUN DETECTED → FOLLOW SSE
            </button>
          )}

          <button
            type="button"
            data-testid="toggle-history-btn"
            onClick={onToggleHistory}
            className={`font-mono text-sm px-3 py-1.5 rounded border transition-colors ${
              historyOpen
                ? "bg-amber-500/20 border-amber-400 text-amber-200"
                : barIsRed
                  ? "bg-red-950/80 border-red-400/60 text-white hover:bg-red-950"
                  : "bg-floor-elevated border-floor-border text-slate-200 hover:border-slate-500"
            }`}
          >
            RUNS ({runCount})
          </button>

          <button
            type="button"
            data-testid="toggle-compare-btn"
            onClick={onToggleCompare}
            className={`font-mono text-sm px-3 py-1.5 rounded border transition-colors ${
              compareMode
                ? "bg-amber-500 text-slate-950 border-amber-400 font-bold"
                : barIsRed
                  ? "bg-red-950/80 border-red-400/60 text-white hover:bg-red-950"
                  : "bg-floor-elevated border-floor-border text-slate-200 hover:border-slate-500"
            }`}
          >
            {compareMode ? "COMPARE: ON" : "COMPARE"}
          </button>

          <button
            type="button"
            data-testid="mute-toggle-btn"
            onClick={onToggleMute}
            aria-label={muted ? "Unmute cord alarm" : "Mute cord alarm"}
            className={`font-mono text-sm px-3 py-1.5 rounded border transition-colors ${
              barIsRed
                ? "bg-red-950/90 border-amber-300/70 text-amber-200 hover:bg-red-950"
                : muted
                  ? "bg-floor-elevated border-floor-border text-slate-400 hover:text-slate-200"
                  : "bg-floor-elevated border-amber-500/40 text-amber-200 hover:border-amber-400"
            }`}
          >
            {muted ? "ALARM: MUTED" : "ALARM: ARMED"}
          </button>
        </div>
      </div>

      {/* Stream & Fixture Transition Toolbar */}
      <div
        className={`border-t px-4 py-2 ${
          barIsRed
            ? "border-red-500/50 bg-red-950/75"
            : "border-floor-border/80 bg-floor-bg/70"
        }`}
      >
        <div className="max-w-[1680px] mx-auto flex flex-wrap items-center justify-between gap-2 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-slate-300">FEED:</span>
            <button
              type="button"
              data-testid="feed-live-btn"
              onClick={onSwitchToServer}
              className={`font-mono text-sm px-2.5 py-1 rounded border ${
                modeSource === "server"
                  ? "bg-emerald-950/80 border-emerald-500/70 text-emerald-200 font-semibold"
                  : "bg-floor-elevated border-floor-border text-slate-300 hover:border-slate-500"
              }`}
            >
              LIVE SSE (:8787)
            </button>
            {connectionState === "offline" && modeSource === "server" && (
              <button
                type="button"
                onClick={onReconnectServer}
                className="font-mono text-sm px-2.5 py-1 rounded border border-floor-border bg-floor-elevated text-slate-300 hover:border-slate-500"
              >
                RETRY SSE
              </button>
            )}
            <button
              type="button"
              data-testid="feed-fixture-btn"
              onClick={() => onStartFixture()}
              className={`font-mono text-sm px-2.5 py-1 rounded border ${
                modeSource === "fixture"
                  ? "bg-amber-950/80 border-amber-500/80 text-amber-200 font-semibold"
                  : "bg-floor-elevated border-floor-border text-slate-300 hover:border-amber-500/50"
              }`}
            >
              REPLAY FIXTURE
            </button>

            <select
              aria-label="Fixture scenario"
              data-testid="fixture-scenario-select"
              value={fixtureScenario}
              onChange={(e) =>
                onChangeFixtureScenario(e.target.value as FixtureScenarioId)
              }
              className="font-mono text-sm bg-floor-elevated border border-floor-border rounded px-2.5 py-1 text-slate-200 focus:outline-none focus:border-amber-500"
            >
              {Object.values(FIXTURE_SCENARIOS).map((sc) => (
                <option key={sc.id} value={sc.id}>
                  {sc.label}
                </option>
              ))}
            </select>

            {modeSource === "fixture" && (
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  data-testid="fixture-play-pause-btn"
                  onClick={onToggleFixturePause}
                  className="font-mono text-sm px-2.5 py-1 rounded border border-floor-border bg-floor-elevated text-slate-200 hover:border-amber-400"
                >
                  {fixturePlaying
                    ? "PAUSE"
                    : fixtureProgress.current >= fixtureProgress.total
                      ? "RESTART"
                      : "RESUME"}
                </button>
                <button
                  type="button"
                  data-testid="fixture-step-btn"
                  onClick={onStepFixture}
                  disabled={fixtureProgress.current >= fixtureProgress.total}
                  className="font-mono text-sm px-2.5 py-1 rounded border border-floor-border bg-floor-elevated text-slate-200 hover:border-amber-400 disabled:opacity-40"
                >
                  STEP +1
                </button>
                <select
                  aria-label="Replay speed"
                  value={String(fixtureSpeed)}
                  onChange={(e) => onChangeFixtureSpeed(Number(e.target.value))}
                  className="font-mono text-sm bg-floor-elevated border border-floor-border rounded px-2 py-1 text-slate-200"
                >
                  <option value="1">1x</option>
                  <option value="2">2x</option>
                  <option value="5">5x</option>
                  <option value="100">INSTANT</option>
                </select>
                <span className="font-mono text-sm text-slate-300 pl-1">
                  {fixtureProgress.current}/{fixtureProgress.total} events
                </span>
              </div>
            )}
          </div>

          <div className="font-mono text-sm text-slate-300">
            {modeSource === "fixture" || activeRun?.inferenceMode === "mock" ? (
              <span className="text-amber-200/90">
                MOCK / FIXTURE TELEMETRY — NO LIVE COST OR SPEED BENCHMARK
                CLAIMS
              </span>
            ) : activeRun?.inferenceMode === "live" ? (
              <span className="text-emerald-300">
                {activeRun.recorded
                  ? "RECORDED FROM A LIVE FIREWORKS RUN"
                  : "LIVE FIREWORKS INFERENCE STREAM"}
              </span>
            ) : (
              <span>WAITING FOR RUN STREAM OR FIXTURE REPLAY</span>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
