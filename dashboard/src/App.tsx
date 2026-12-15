import React, {
  useCallback,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
} from "react";
import { ConnectionState, EventEnvelope, RunState } from "./types";
import {
  createInitialDashboardState,
  dashboardReducer,
  selectLineStatus,
  selectSessionYield,
} from "./state/reducer";
import {
  connectEventStream,
  fetchRunDetail,
  fetchRunsList,
  resolveApiBaseUrl,
} from "./api/client";
import { FIXTURE_SCENARIOS, FixtureScenarioId } from "./fixtures/demoFixtures";
import {
  persistMuted,
  playCordPullAlarm,
  readInitialMuted,
} from "./audio/alarm";
import { TopBar } from "./components/TopBar";
import { FactoryLine } from "./components/FactoryLine";
import { ScentMap } from "./components/ScentMap";
import { SwarmPanel } from "./components/SwarmPanel";
import { ReworkOrders } from "./components/ReworkOrders";
import { ReceiptCard } from "./components/ReceiptCard";
import { CompareView } from "./components/CompareView";
import { RunHistoryDrawer } from "./components/RunHistoryDrawer";

function readInitialQueryFlags(): {
  compare: boolean;
  autoFixture: boolean;
  scenario: FixtureScenarioId;
} {
  if (typeof window === "undefined") {
    return { compare: false, autoFixture: false, scenario: "full_loop" };
  }
  const params = new URLSearchParams(window.location.search);
  const compare =
    params.get("compare") === "1" || params.get("compare") === "true";
  const autoFixture =
    params.get("fixture") === "1" || params.get("fixture") === "true";
  const rawScenario = params.get("scenario") as FixtureScenarioId | null;
  const scenario: FixtureScenarioId =
    rawScenario && rawScenario in FIXTURE_SCENARIOS
      ? rawScenario
      : compare
        ? "compare_pair"
        : "full_loop";
  return { compare, autoFixture, scenario };
}

function syncCompareQueryParam(enabled: boolean): void {
  if (typeof window === "undefined") return;
  try {
    const url = new URL(window.location.href);
    if (enabled) {
      url.searchParams.set("compare", "1");
    } else {
      url.searchParams.delete("compare");
    }
    window.history.replaceState({}, "", url.toString());
  } catch {
    // Ignore URL update issues in non-standard environments
  }
}

export const App: React.FC = () => {
  const initialFlags = useMemo(() => readInitialQueryFlags(), []);
  const apiBase = useMemo(() => resolveApiBaseUrl(), []);

  const [state, dispatch] = useReducer(
    dashboardReducer,
    undefined,
    createInitialDashboardState,
  );

  const [connectionState, setConnectionState] =
    useState<ConnectionState>("connecting");
  const [reconnectNonce, setReconnectNonce] = useState(0);
  const [modeSource, setModeSource] = useState<"server" | "fixture">(
    initialFlags.autoFixture ? "fixture" : "server",
  );
  const [compareMode, setCompareMode] = useState<boolean>(initialFlags.compare);
  const [historyOpen, setHistoryOpen] = useState<boolean>(false);
  const [muted, setMuted] = useState<boolean>(() => readInitialMuted());
  const [liveEventPendingInBackground, setLiveEventPendingInBackground] =
    useState<boolean>(false);

  // Fixture Replay Controller State
  const [fixtureScenario, setFixtureScenario] = useState<FixtureScenarioId>(
    initialFlags.scenario,
  );
  const [fixtureSpeed, setFixtureSpeed] = useState<number>(2);
  const [fixturePlaying, setFixturePlaying] = useState<boolean>(false);
  const [fixtureCursor, setFixtureCursor] = useState<number>(0);

  const [nowMs, setNowMs] = useState<number>(() => Date.now());

  const modeSourceRef = useRef(modeSource);
  modeSourceRef.current = modeSource;

  const hydratedRunIdsRef = useRef<Set<string>>(new Set());
  const prevCordCounterRef = useRef<number>(0);

  const currentFixtureEvents: EventEnvelope[] = useMemo(
    () => FIXTURE_SCENARIOS[fixtureScenario].events,
    [fixtureScenario],
  );

  // Sync GET /runs list
  const refreshServerRuns = useCallback(() => {
    const controller = new AbortController();
    void fetchRunsList(apiBase, controller.signal)
      .then((runs) => {
        dispatch({ type: "HYDRATE_RUNS_LIST", runs });
      })
      .catch(() => {
        // Server may not be running yet; handled cleanly by offline state
      });
    return () => controller.abort();
  }, [apiBase]);

  // Connect real EventSource to GET /events/stream + initial GET /runs
  useEffect(() => {
    const abortRuns = refreshServerRuns();
    const disconnect = connectEventStream({
      baseUrl: apiBase,
      onStatusChange: (status) => {
        setConnectionState(status);
      },
      onEvent: (event) => {
        const inFixture = modeSourceRef.current === "fixture";
        if (inFixture) {
          setLiveEventPendingInBackground(true);
        }
        dispatch({
          type: "EVENT_RECEIVED",
          event,
          source: "live",
          silentAlarm: inFixture,
          followNewRun: !inFixture,
        });
      },
    });

    return () => {
      abortRuns();
      disconnect();
    };
  }, [apiBase, reconnectNonce, refreshServerRuns]);

  // Hydrate GET /runs/{id} for server runs missing authoritative diff hunks
  useEffect(() => {
    const candidates: string[] = [];
    for (const id of state.runOrder) {
      const r = state.runsById[id];
      if (
        r &&
        r.source !== "fixture" &&
        r.needsHydration &&
        !hydratedRunIdsRef.current.has(id)
      ) {
        candidates.push(id);
      }
    }
    if (candidates.length === 0) return;

    const controllers: AbortController[] = [];
    for (const runId of candidates) {
      hydratedRunIdsRef.current.add(runId);
      const ctrl = new AbortController();
      controllers.push(ctrl);
      void fetchRunDetail(apiBase, runId, ctrl.signal)
        .then((detail) => {
          dispatch({
            type: "HYDRATE_RUN_DETAIL",
            runId,
            detail,
            source: "history",
          });
        })
        .catch(() => {
          // Allow retry later if selected explicitly
        });
    }

    return () => {
      controllers.forEach((c) => c.abort());
    };
  }, [apiBase, state.runOrder, state.runsById]);

  // Auto-start fixture when ?fixture=1 is in URL
  const autoStartedRef = useRef(false);
  useEffect(() => {
    if (initialFlags.autoFixture && !autoStartedRef.current) {
      autoStartedRef.current = true;
      setFixtureCursor(0);
      setFixturePlaying(true);
    }
  }, [initialFlags.autoFixture]);

  // Fixture Replay Timer Loop
  useEffect(() => {
    if (modeSource !== "fixture" || !fixturePlaying) return;

    if (fixtureCursor >= currentFixtureEvents.length) {
      setFixturePlaying(false);
      return;
    }

    if (fixtureSpeed >= 100) {
      const remaining = currentFixtureEvents.slice(fixtureCursor);
      dispatch({
        type: "EVENTS_BATCH_RECEIVED",
        events: remaining,
        source: "fixture",
        selectLatest: true,
      });
      setFixtureCursor(currentFixtureEvents.length);
      setFixturePlaying(false);
      return;
    }

    const nextEvent = currentFixtureEvents[fixtureCursor];
    const baseDelay =
      nextEvent.type === "cord.pulled"
        ? 380
        : nextEvent.type === "gen.finished" ||
            nextEvent.type === "scent.updated"
          ? 240
          : nextEvent.type === "run.started"
            ? 180
            : 85;
    const delay = Math.max(18, Math.round(baseDelay / fixtureSpeed));

    const timer = setTimeout(() => {
      dispatch({
        type: "EVENT_RECEIVED",
        event: nextEvent,
        source: "fixture",
        followNewRun: true,
      });
      setFixtureCursor((c) => c + 1);
    }, delay);

    return () => clearTimeout(timer);
  }, [
    modeSource,
    fixturePlaying,
    fixtureCursor,
    fixtureSpeed,
    currentFixtureEvents,
  ]);

  // Play short alarm on cord.pulled unless muted
  useEffect(() => {
    if (state.cordPullCounter > prevCordCounterRef.current) {
      prevCordCounterRef.current = state.cordPullCounter;
      if (!muted) {
        playCordPullAlarm();
      }
    }
  }, [state.cordPullCounter, muted]);

  // Live clock ticker while any run is in-flight
  const hasRunningRun = useMemo(
    () =>
      state.runOrder.some((id) => {
        const r = state.runsById[id];
        return r && !r.finishedAt;
      }),
    [state.runOrder, state.runsById],
  );

  useEffect(() => {
    if (!hasRunningRun) return;
    const interval = setInterval(() => setNowMs(Date.now()), 120);
    return () => clearInterval(interval);
  }, [hasRunningRun]);

  // Handlers
  const startFixtureReplay = useCallback(
    (scenarioOverride?: FixtureScenarioId) => {
      const targetScenario = scenarioOverride ?? fixtureScenario;
      if (scenarioOverride) {
        setFixtureScenario(scenarioOverride);
      }
      setModeSource("fixture");
      setFixturePlaying(false);
      setFixtureCursor(0);
      dispatch({ type: "CLEAR_FIXTURE_RUNS" });
      // Defer play start to next microtask so cursor=0 commits cleanly
      queueMicrotask(() => {
        setFixtureScenario(targetScenario);
        setFixturePlaying(true);
      });
    },
    [fixtureScenario],
  );

  const switchToLiveServer = useCallback(() => {
    setFixturePlaying(false);
    setFixtureCursor(0);
    setModeSource("server");
    setLiveEventPendingInBackground(false);
    dispatch({ type: "CLEAR_FIXTURE_RUNS" });
    refreshServerRuns();
  }, [refreshServerRuns]);

  const handleToggleFixturePause = useCallback(() => {
    if (fixtureCursor >= currentFixtureEvents.length) {
      startFixtureReplay(fixtureScenario);
    } else {
      setFixturePlaying((p) => !p);
    }
  }, [
    fixtureCursor,
    currentFixtureEvents.length,
    startFixtureReplay,
    fixtureScenario,
  ]);

  const handleStepFixture = useCallback(() => {
    if (fixtureCursor >= currentFixtureEvents.length) return;
    setFixturePlaying(false);
    const ev = currentFixtureEvents[fixtureCursor];
    dispatch({
      type: "EVENT_RECEIVED",
      event: ev,
      source: "fixture",
      followNewRun: true,
    });
    setFixtureCursor((c) => c + 1);
  }, [fixtureCursor, currentFixtureEvents]);

  const handleChangeScenario = useCallback(
    (scenario: FixtureScenarioId) => {
      setFixtureScenario(scenario);
      if (modeSource === "fixture") {
        setFixturePlaying(false);
        setFixtureCursor(0);
        dispatch({ type: "CLEAR_FIXTURE_RUNS" });
        queueMicrotask(() => setFixturePlaying(true));
      }
    },
    [modeSource],
  );

  const handleToggleCompare = useCallback(() => {
    setCompareMode((prev) => {
      const next = !prev;
      syncCompareQueryParam(next);
      return next;
    });
  }, []);

  const handleToggleMute = useCallback(() => {
    setMuted((prev) => {
      const next = !prev;
      persistMuted(next);
      return next;
    });
  }, []);

  const orderedRuns: RunState[] = useMemo(
    () =>
      state.runOrder
        .map((id) => state.runsById[id])
        .filter((r): r is RunState => Boolean(r)),
    [state.runOrder, state.runsById],
  );

  const activeRun: RunState | null = useMemo(() => {
    if (state.activeRunId && state.runsById[state.activeRunId]) {
      return state.runsById[state.activeRunId];
    }
    return orderedRuns.length > 0 ? orderedRuns[orderedRuns.length - 1] : null;
  }, [state.activeRunId, state.runsById, orderedRuns]);

  const comparePrimaryRun = state.compareRunIds[0]
    ? (state.runsById[state.compareRunIds[0]] ?? null)
    : null;
  const compareSecondaryRun = state.compareRunIds[1]
    ? (state.runsById[state.compareRunIds[1]] ?? null)
    : null;

  const lineStatus = selectLineStatus(activeRun);
  const cordAlertActive =
    lineStatus === "STOPPED" ||
    lineStatus === "ESCALATED" ||
    (compareMode &&
      (selectLineStatus(comparePrimaryRun) === "STOPPED" ||
        selectLineStatus(compareSecondaryRun) === "STOPPED"));

  const yieldSummary = useMemo(
    () =>
      selectSessionYield(
        state,
        modeSource === "fixture" ? "fixture" : undefined,
      ),
    [state, modeSource],
  );

  return (
    <div className="min-h-screen bg-floor-bg text-slate-100 floor-min-text flex flex-col">
      <TopBar
        activeRun={activeRun}
        lineStatus={lineStatus}
        cordAlertActive={cordAlertActive}
        connectionState={connectionState}
        modeSource={modeSource}
        fixturePlaying={fixturePlaying}
        fixtureScenario={fixtureScenario}
        fixtureSpeed={fixtureSpeed}
        fixtureProgress={{
          current: fixtureCursor,
          total: currentFixtureEvents.length,
        }}
        compareMode={compareMode}
        historyOpen={historyOpen}
        runCount={orderedRuns.length}
        liveEventPendingInBackground={liveEventPendingInBackground}
        muted={muted}
        onToggleMute={handleToggleMute}
        onToggleCompare={handleToggleCompare}
        onToggleHistory={() => setHistoryOpen((o) => !o)}
        onSwitchToServer={switchToLiveServer}
        onStartFixture={startFixtureReplay}
        onToggleFixturePause={handleToggleFixturePause}
        onStepFixture={handleStepFixture}
        onChangeFixtureScenario={handleChangeScenario}
        onChangeFixtureSpeed={setFixtureSpeed}
        onReconnectServer={() => setReconnectNonce((n) => n + 1)}
      />

      <main className="max-w-[1680px] w-full mx-auto px-4 py-4 flex-1 space-y-4">
        {/* Offline Server Helper Banner when no runs exist yet */}
        {modeSource === "server" &&
          orderedRuns.length === 0 &&
          connectionState === "offline" && (
            <div
              data-testid="offline-empty-banner"
              className="rounded-md border border-amber-500/40 bg-amber-950/20 px-4 py-3 flex flex-wrap items-center justify-between gap-3"
            >
              <div className="text-sm text-slate-200">
                <span className="font-mono font-bold text-amber-300">
                  EVENT SERVER OFFLINE ({apiBase || "same-origin"}
                  /events/stream)
                </span>{" "}
                — Start{" "}
                <code className="font-mono text-amber-200">
                  uv run andon serve
                </code>{" "}
                for live SSE inspection, or launch a local deterministic fixture
                replay now.
              </div>
              <div className="flex flex-wrap items-center gap-2 font-mono text-sm">
                <button
                  type="button"
                  onClick={() => startFixtureReplay("full_loop")}
                  className="px-3 py-1.5 rounded bg-amber-500 text-slate-950 font-bold hover:bg-amber-400"
                >
                  LAUNCH DEMO FIXTURE
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setCompareMode(true);
                    syncCompareQueryParam(true);
                    startFixtureReplay("compare_pair");
                  }}
                  className="px-3 py-1.5 rounded border border-amber-500/60 bg-floor-elevated text-amber-200 hover:border-amber-400"
                >
                  COMPARE PAIR (?compare=1)
                </button>
              </div>
            </div>
          )}

        {/* Collapsible Run History Drawer */}
        {historyOpen && (
          <RunHistoryDrawer
            runs={orderedRuns}
            activeRunId={activeRun?.runId ?? null}
            compareMode={compareMode}
            compareRunIds={state.compareRunIds}
            nowMs={nowMs}
            onSelectRun={(runId) =>
              dispatch({ type: "SELECT_ACTIVE_RUN", runId })
            }
            onAssignCompareSlot={(slot, runId) =>
              dispatch({
                type: "SET_COMPARE_RUNS",
                ...(slot === 0
                  ? { primaryRunId: runId }
                  : { secondaryRunId: runId }),
              })
            }
            onRefreshServerRuns={refreshServerRuns}
          />
        )}

        {/* Stacked Compare Mode (?compare=1) */}
        {compareMode && (
          <CompareView
            runs={orderedRuns}
            primaryRun={comparePrimaryRun}
            secondaryRun={compareSecondaryRun}
            nowMs={nowMs}
            onSelectSlot={(slot, runId) =>
              dispatch({
                type: "SET_COMPARE_RUNS",
                ...(slot === 0
                  ? { primaryRunId: runId || null }
                  : { secondaryRunId: runId || null }),
              })
            }
            onInspectRunOnFloor={(runId) =>
              dispatch({ type: "SELECT_ACTIVE_RUN", runId })
            }
            onLoadCompareFixture={() => startFixtureReplay("compare_pair")}
          />
        )}

        {/* Single-Screen Factory Conveyor */}
        <FactoryLine run={activeRun} nowMs={nowMs} />

        {/* Middle Split: Scent Map + Swarm */}
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          <ScentMap run={activeRun} />
          <SwarmPanel run={activeRun} />
        </div>

        {/* Bottom Split: Rework Orders + Receipt / Metrics */}
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          <ReworkOrders run={activeRun} />
          <ReceiptCard
            run={activeRun}
            yieldSummary={yieldSummary}
            nowMs={nowMs}
          />
        </div>
      </main>
    </div>
  );
};
