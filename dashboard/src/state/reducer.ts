import {
  ATTACK_STYLES,
  CodeRow,
  DashboardState,
  EVENT_TYPES,
  EventEnvelope,
  EventType,
  GenerationSummary,
  Hunk,
  InferenceMode,
  LineStatus,
  Metrics,
  Mutant,
  MutantStatus,
  RunSource,
  RunState,
  ScheduledJob,
  TicketStage,
  Verdict,
} from "../types";

export const DEFAULT_SPECIALIST_WEIGHTS: Record<string, number> =
  Object.fromEntries(
    ATTACK_STYLES.map((style) => [style, 1 / ATTACK_STYLES.length]),
  );

const VALID_EVENT_TYPES = new Set<string>(EVENT_TYPES);
const VALID_STAGES = new Set<TicketStage>([
  "intake",
  "assembly",
  "inspection",
  "rework",
  "shipped",
  "escalated",
]);
const VALID_VERDICTS = new Set<Verdict>([
  "pass",
  "cord",
  "escalate",
  "unverified",
]);
const VALID_MUTANT_STATUS = new Set<MutantStatus>([
  "proposed",
  "invalid",
  "equivalent",
  "killed",
  "survived",
  "error",
]);

export function createInitialDashboardState(): DashboardState {
  return {
    runsById: {},
    runOrder: [],
    activeRunId: null,
    compareRunIds: [null, null],
    cordPullCounter: 0,
    lastCordRunId: null,
  };
}

export function createEmptyRunState(
  runId: string,
  source: RunSource = "live",
  needsHydration = false,
): RunState {
  return {
    runId,
    source,
    repo: "",
    base: "",
    task: "",
    ultra: null,
    inferenceMode: "unknown",
    ticketId: runId,
    stage: "intake",
    round: 1,
    changedLinesCount: 0,
    hunks: [],
    codeRows: [],
    currentGeneration: 0,
    totalGenerationsSeen: 0,
    generations: {},
    mutantsById: {},
    mutantOrder: [],
    scheduledJobs: {},
    scentByLine: {},
    maxScent: 0.1,
    specialistWeights: { ...DEFAULT_SPECIALIST_WEIGHTS },
    cordPulled: false,
    cordPulledAt: null,
    survivorIds: [],
    reworkOrders: [],
    verdict: null,
    metrics: null,
    uncoveredLines: [],
    message: "",
    receipt: null,
    startedAt: null,
    updatedAt: null,
    finishedAt: null,
    lastSeq: -1,
    seqGapCount: 0,
    eventCount: 0,
    processedSeqs: {},
    needsHydration,
  };
}

function asRecord(val: unknown): Record<string, unknown> {
  if (val && typeof val === "object" && !Array.isArray(val)) {
    return val as Record<string, unknown>;
  }
  return {};
}

function asString(val: unknown, fallback = ""): string {
  return typeof val === "string" ? val : fallback;
}

function asNumber(val: unknown, fallback = 0): number {
  return typeof val === "number" && Number.isFinite(val) ? val : fallback;
}

function asNullableNumber(val: unknown): number | null {
  return typeof val === "number" && Number.isFinite(val) ? val : null;
}

function asStringArray(val: unknown): string[] {
  if (!Array.isArray(val)) return [];
  return val.filter((item): item is string => typeof item === "string");
}

export function parseInferenceMode(
  val: unknown,
  fallback: InferenceMode = "unknown",
): InferenceMode {
  if (val === "mock" || val === "live") {
    return val;
  }
  return fallback;
}

export function isValidEventEnvelope(raw: unknown): raw is EventEnvelope {
  const obj = asRecord(raw);
  return (
    typeof obj.run_id === "string" &&
    obj.run_id.length > 0 &&
    typeof obj.seq === "number" &&
    Number.isFinite(obj.seq) &&
    typeof obj.type === "string" &&
    VALID_EVENT_TYPES.has(obj.type) &&
    typeof obj.ts === "string"
  );
}

export function parseHunks(raw: unknown): Hunk[] {
  if (!Array.isArray(raw)) return [];
  const result: Hunk[] = [];
  for (const item of raw) {
    const obj = asRecord(item);
    const file = asString(obj.file);
    const start = asNumber(obj.start, 0);
    const end = asNumber(obj.end, start);
    const text = asString(obj.text);
    if (file && start >= 1 && end >= start) {
      result.push({ file, start, end, text });
    }
  }
  return result;
}

export function buildCodeRowsFromHunks(hunks: Hunk[]): CodeRow[] {
  const rowsByKey = new Map<string, CodeRow>();
  hunks.forEach((hunk, hunkIndex) => {
    const normalized = hunk.text.replace(/\r\n/g, "\n");
    const split = normalized.split("\n");
    if (split.length > 1 && split[split.length - 1] === "") {
      split.pop();
    }
    const expectedCount = hunk.end - hunk.start + 1;
    const totalLines = Math.max(split.length, expectedCount);
    for (let i = 0; i < totalLines; i += 1) {
      const lineNum = hunk.start + i;
      if (lineNum > hunk.end && i >= split.length) break;
      const rawLine = split[i] ?? "";
      const key = `${hunk.file}:${lineNum}`;
      rowsByKey.set(key, {
        key,
        file: hunk.file,
        line: lineNum,
        text: rawLine,
        hunkIndex,
        inferred: false,
      });
    }
  });
  return sortCodeRows(Array.from(rowsByKey.values()));
}

export function parseExplicitCodeRows(raw: unknown): CodeRow[] {
  if (!Array.isArray(raw)) return [];
  const rows: CodeRow[] = [];
  raw.forEach((item, idx) => {
    const obj = asRecord(item);
    const file = asString(obj.file);
    const line = asNumber(obj.line ?? obj.line_number, 0);
    const text = asString(obj.text ?? obj.code ?? "");
    if (file && line >= 1) {
      rows.push({
        key: `${file}:${line}`,
        file,
        line,
        text,
        hunkIndex: asNumber(obj.hunk_index, idx),
        inferred: false,
      });
    }
  });
  return sortCodeRows(rows);
}

export function parseUnifiedDiffToCodeRows(diffText: string): CodeRow[] {
  if (!diffText.trim()) return [];
  const lines = diffText.replace(/\r\n/g, "\n").split("\n");
  const rowsByKey = new Map<string, CodeRow>();
  let currentFile = "";
  let currentLine = 0;
  let hunkIndex = -1;

  for (const raw of lines) {
    if (raw.startsWith("+++ ")) {
      const target = raw.slice(4).trim();
      currentFile = target.startsWith("b/") ? target.slice(2) : target;
      continue;
    }
    const hunkMatch = /^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@/.exec(raw);
    if (hunkMatch) {
      currentLine = Number.parseInt(hunkMatch[1], 10);
      hunkIndex += 1;
      continue;
    }
    if (!currentFile || hunkIndex < 0) continue;
    if (raw.startsWith("-")) continue;
    if (raw.startsWith("+") || raw.startsWith(" ")) {
      const key = `${currentFile}:${currentLine}`;
      rowsByKey.set(key, {
        key,
        file: currentFile,
        line: currentLine,
        text: raw.slice(1),
        hunkIndex,
        inferred: false,
      });
      currentLine += 1;
    }
  }
  return sortCodeRows(Array.from(rowsByKey.values()));
}

function sortCodeRows(rows: CodeRow[]): CodeRow[] {
  return [...rows].sort((a, b) => {
    if (a.file !== b.file) return a.file.localeCompare(b.file);
    return a.line - b.line;
  });
}

function mergeInferredRowsFromMutant(
  existing: CodeRow[],
  mutant: Mutant,
): CodeRow[] {
  if (!mutant.file || mutant.line_start < 1) return existing;
  const hasAuthoritative = existing.some(
    (r) => !r.inferred && r.file === mutant.file,
  );
  if (hasAuthoritative) return existing;

  const map = new Map<string, CodeRow>(existing.map((r) => [r.key, r]));
  const split = mutant.original.replace(/\r\n/g, "\n").split("\n");
  if (split.length > 1 && split[split.length - 1] === "") {
    split.pop();
  }
  const span = Math.max(split.length, mutant.line_end - mutant.line_start + 1);
  for (let i = 0; i < span; i += 1) {
    const line = mutant.line_start + i;
    const key = `${mutant.file}:${line}`;
    const prev = map.get(key);
    const text = split[i] ?? prev?.text ?? "";
    if (!prev || (prev.inferred && !prev.text && text)) {
      map.set(key, {
        key,
        file: mutant.file,
        line,
        text,
        hunkIndex: 0,
        inferred: true,
      });
    }
  }
  return sortCodeRows(Array.from(map.values()));
}

function mergeInferredRowsFromScent(
  existing: CodeRow[],
  scentMap: Record<string, number>,
): CodeRow[] {
  const hasAuthoritative = existing.some((r) => !r.inferred);
  if (hasAuthoritative) return existing;

  const map = new Map<string, CodeRow>(existing.map((r) => [r.key, r]));
  let added = false;
  for (const key of Object.keys(scentMap)) {
    if (map.has(key)) continue;
    const colonIdx = key.lastIndexOf(":");
    if (colonIdx <= 0) continue;
    const file = key.slice(0, colonIdx);
    const line = Number.parseInt(key.slice(colonIdx + 1), 10);
    if (!file || !Number.isFinite(line) || line < 1) continue;
    map.set(key, {
      key,
      file,
      line,
      text: "",
      hunkIndex: 0,
      inferred: true,
    });
    added = true;
  }
  return added ? sortCodeRows(Array.from(map.values())) : existing;
}

function parseMetrics(
  raw: unknown,
  existing: Metrics | null = null,
): Metrics | null {
  const obj = asRecord(raw);
  if (Object.keys(obj).length === 0) return existing;

  const phaseRaw = asRecord(obj.phase_ms);
  const phaseMs: Record<string, number> = {};
  for (const [k, v] of Object.entries(phaseRaw)) {
    if (typeof v === "number" && Number.isFinite(v)) {
      phaseMs[k] = v;
    }
  }

  return {
    attacks: asNumber(obj.attacks, existing?.attacks ?? 0),
    valid: asNumber(obj.valid, existing?.valid ?? 0),
    killed: asNumber(obj.killed, existing?.killed ?? 0),
    survived: asNumber(obj.survived, existing?.survived ?? 0),
    rejected: asNumber(obj.rejected, existing?.rejected ?? 0),
    wall_ms: asNumber(obj.wall_ms, existing?.wall_ms ?? 0),
    model_calls: asNumber(obj.model_calls, existing?.model_calls ?? 0),
    prompt_tokens:
      "prompt_tokens" in obj
        ? asNullableNumber(obj.prompt_tokens)
        : (existing?.prompt_tokens ?? null),
    completion_tokens:
      "completion_tokens" in obj
        ? asNullableNumber(obj.completion_tokens)
        : (existing?.completion_tokens ?? null),
    cost_usd:
      "cost_usd" in obj
        ? asNullableNumber(obj.cost_usd)
        : (existing?.cost_usd ?? null),
    open_model_share:
      "open_model_share" in obj
        ? asNullableNumber(obj.open_model_share)
        : (existing?.open_model_share ?? null),
    phase_ms: Object.keys(phaseMs).length > 0 ? phaseMs : existing?.phase_ms,
    max_concurrency: asNumber(
      obj.max_concurrency,
      existing?.max_concurrency ?? 0,
    ),
  };
}

function parseMutantPayload(raw: unknown, existing?: Mutant): Mutant | null {
  const container = asRecord(raw);
  const obj =
    container.mutant && typeof container.mutant === "object"
      ? asRecord(container.mutant)
      : container;
  const id = asString(obj.id, existing?.id ?? "");
  if (!id) return null;

  const rawStatus = asString(
    obj.status,
    existing?.status ?? "proposed",
  ) as MutantStatus;
  const incomingStatus: MutantStatus = VALID_MUTANT_STATUS.has(rawStatus)
    ? rawStatus
    : "proposed";

  // If a terminal outcome arrived out-of-order before mutant.proposed, preserve terminal status
  const preserveTerminal =
    existing && existing.status !== "proposed" && incomingStatus === "proposed";

  const lineStart = asNumber(obj.line_start, existing?.line_start ?? 1);
  const lineEnd = Math.max(
    lineStart,
    asNumber(obj.line_end, existing?.line_end ?? lineStart),
  );

  return {
    id,
    generation: Math.max(
      1,
      asNumber(obj.generation, existing?.generation ?? 1),
    ),
    parent_ids: Array.isArray(obj.parent_ids)
      ? asStringArray(obj.parent_ids)
      : (existing?.parent_ids ?? []),
    style: asString(obj.style, existing?.style ?? "boundary"),
    file: asString(obj.file, existing?.file ?? ""),
    line_start: lineStart,
    line_end: lineEnd,
    original: asString(obj.original, existing?.original ?? ""),
    replacement: asString(obj.replacement, existing?.replacement ?? ""),
    rationale: asString(obj.rationale, existing?.rationale ?? ""),
    status: preserveTerminal ? existing.status : incomingStatus,
    killed_by:
      Array.isArray(obj.killed_by) && obj.killed_by.length > 0
        ? asStringArray(obj.killed_by)
        : (existing?.killed_by ?? []),
    latency_ms: asNumber(obj.latency_ms, existing?.latency_ms ?? 0),
    test_ms: existing?.test_ms,
    reject_reason: existing?.reject_reason,
    reject_stage: existing?.reject_stage,
    reject_detail: existing?.reject_detail,
    duplicate_of: existing?.duplicate_of,
  };
}

/** Recordings made before lineage capture have no jobs and yield an empty map. */
function parseScheduledJobs(
  raw: unknown,
  generation: number,
): Record<string, ScheduledJob> {
  const jobs: Record<string, ScheduledJob> = {};
  if (!Array.isArray(raw)) return jobs;
  for (const entry of raw) {
    const obj = asRecord(entry);
    const id = asString(obj.id);
    if (!id) continue;
    jobs[id] = {
      id,
      generation,
      target: asString(obj.target),
      style: asString(obj.style, "boundary"),
      parent_ids: asStringArray(obj.parent_ids),
    };
  }
  return jobs;
}

/** Represent an attempt that ended before it produced a patch. */
function placeholderMutant(run: RunState, id: string): Mutant {
  const job = run.scheduledJobs[id];
  return {
    id,
    generation: job?.generation ?? Math.max(1, run.currentGeneration),
    parent_ids: job?.parent_ids ?? [],
    style: job?.style ?? "boundary",
    file: "",
    line_start: 1,
    line_end: 1,
    original: "",
    replacement: "",
    rationale: "",
    status: "proposed",
    killed_by: [],
    latency_ms: 0,
  };
}

function ensureGenerationSummary(
  generations: Record<number, GenerationSummary>,
  generation: number,
): GenerationSummary {
  return (
    generations[generation] ?? {
      generation,
      population: 0,
      targetLines: [],
      killed: 0,
      survived: 0,
      rejected: 0,
      wallMs: null,
      finished: false,
    }
  );
}

function pickEarlierIso(a: string | null, b: string): string {
  if (!a) return b;
  return Date.parse(b) < Date.parse(a) ? b : a;
}

function pickLaterIso(a: string | null, b: string): string {
  if (!a) return b;
  return Date.parse(b) > Date.parse(a) ? b : a;
}

export type DashboardAction =
  | {
      type: "EVENT_RECEIVED";
      event: EventEnvelope;
      source?: RunSource;
      silentAlarm?: boolean;
      followNewRun?: boolean;
    }
  | {
      type: "EVENTS_BATCH_RECEIVED";
      events: EventEnvelope[];
      source?: RunSource;
      silentAlarm?: boolean;
      selectLatest?: boolean;
    }
  | {
      type: "HYDRATE_RUNS_LIST";
      runs: unknown;
    }
  | {
      type: "HYDRATE_RUN_DETAIL";
      runId: string;
      detail: unknown;
      source?: RunSource;
    }
  | {
      type: "SELECT_ACTIVE_RUN";
      runId: string | null;
    }
  | {
      type: "SET_COMPARE_RUNS";
      primaryRunId?: string | null;
      secondaryRunId?: string | null;
    }
  | {
      type: "CLEAR_FIXTURE_RUNS";
    }
  | {
      type: "RESET_ALL";
    };

function applySingleEvent(
  state: DashboardState,
  event: EventEnvelope,
  source: RunSource,
  silentAlarm: boolean,
  followNewRun: boolean,
): DashboardState {
  if (!isValidEventEnvelope(event)) {
    return state;
  }

  const runId = event.run_id;
  const existingRun = state.runsById[runId];
  const isNewRun = !existingRun;

  if (existingRun && existingRun.processedSeqs[event.seq]) {
    return state;
  }

  const baseRun =
    existingRun ??
    createEmptyRunState(runId, source, event.type !== "run.started");

  const nextProcessedSeqs = {
    ...baseRun.processedSeqs,
    [event.seq]: true as const,
  };
  let seqGapCount = baseRun.seqGapCount;
  if (baseRun.lastSeq >= 0 && event.seq > baseRun.lastSeq + 1) {
    seqGapCount += event.seq - baseRun.lastSeq - 1;
  }
  const lastSeq = Math.max(baseRun.lastSeq, event.seq);

  let nextRun: RunState = {
    ...baseRun,
    source:
      baseRun.source === "history" && source === "live"
        ? "live"
        : baseRun.source,
    processedSeqs: nextProcessedSeqs,
    lastSeq,
    seqGapCount,
    eventCount: baseRun.eventCount + 1,
    startedAt: pickEarlierIso(baseRun.startedAt, event.ts),
    updatedAt: pickLaterIso(baseRun.updatedAt, event.ts),
  };

  const data = asRecord(event.data);
  let cordTriggeredNow = false;

  switch (event.type as EventType) {
    case "run.started": {
      const hunks = parseHunks(data.hunks);
      const explicitRows = parseExplicitCodeRows(data.code_rows);
      const nextHunks = hunks.length > 0 ? hunks : nextRun.hunks;
      const builtRows =
        explicitRows.length > 0
          ? explicitRows
          : hunks.length > 0
            ? buildCodeRowsFromHunks(hunks)
            : nextRun.codeRows;

      const rawChanged = data.changed_lines;
      const changedLinesCount =
        typeof rawChanged === "number"
          ? rawChanged
          : Array.isArray(rawChanged)
            ? rawChanged.length
            : builtRows.length || nextRun.changedLinesCount;

      nextRun = {
        ...nextRun,
        recorded: data.recorded === true || nextRun.recorded,
        repo: asString(data.repo, nextRun.repo),
        base: asString(data.base, nextRun.base),
        task: asString(data.task, nextRun.task),
        ultra: typeof data.ultra === "boolean" ? data.ultra : nextRun.ultra,
        inferenceMode: parseInferenceMode(
          data.inference_mode,
          nextRun.inferenceMode,
        ),
        ticketId: asString(data.ticket_id, nextRun.ticketId || runId),
        round: Math.max(1, asNumber(data.round, nextRun.round)),
        changedLinesCount,
        hunks: nextHunks,
        codeRows: builtRows,
        needsHydration:
          source !== "fixture" &&
          builtRows.filter((r) => !r.inferred).length === 0,
      };
      break;
    }

    case "ticket.stage": {
      const rawStage = asString(data.stage) as TicketStage;
      const stage = VALID_STAGES.has(rawStage) ? rawStage : nextRun.stage;
      nextRun = {
        ...nextRun,
        ticketId: asString(data.ticket_id, nextRun.ticketId),
        stage,
      };
      break;
    }

    case "gen.started": {
      const gen = Math.max(
        1,
        asNumber(data.generation, nextRun.currentGeneration + 1),
      );
      const prevGen = ensureGenerationSummary(nextRun.generations, gen);
      const targetLines = Array.isArray(data.target_lines)
        ? asStringArray(data.target_lines)
        : prevGen.targetLines;
      const nextStage: TicketStage =
        nextRun.stage === "intake" || nextRun.stage === "assembly"
          ? "inspection"
          : nextRun.stage;

      nextRun = {
        ...nextRun,
        stage: nextStage,
        currentGeneration: Math.max(nextRun.currentGeneration, gen),
        totalGenerationsSeen: Math.max(nextRun.totalGenerationsSeen, gen),
        generations: {
          ...nextRun.generations,
          [gen]: {
            ...prevGen,
            population: asNumber(data.population, prevGen.population),
            targetLines,
          },
        },
        scheduledJobs: {
          ...nextRun.scheduledJobs,
          ...parseScheduledJobs(data.jobs, gen),
        },
      };
      break;
    }

    case "mutant.proposed": {
      const mutant = parseMutantPayload(
        data,
        typeof data.id === "string" ? nextRun.mutantsById[data.id] : undefined,
      );
      if (mutant) {
        const exists = Boolean(nextRun.mutantsById[mutant.id]);
        const nextOrder = exists
          ? nextRun.mutantOrder
          : [...nextRun.mutantOrder, mutant.id];
        nextRun = {
          ...nextRun,
          currentGeneration: Math.max(
            nextRun.currentGeneration,
            mutant.generation,
          ),
          totalGenerationsSeen: Math.max(
            nextRun.totalGenerationsSeen,
            mutant.generation,
          ),
          mutantsById: {
            ...nextRun.mutantsById,
            [mutant.id]: mutant,
          },
          mutantOrder: nextOrder,
          codeRows: mergeInferredRowsFromMutant(nextRun.codeRows, mutant),
        };
      }
      break;
    }

    case "mutant.rejected": {
      const id = asString(data.id);
      if (id) {
        const reason = asString(data.reason, "invalid");
        const mappedStatus: MutantStatus =
          reason === "equivalent"
            ? "equivalent"
            : reason === "error"
              ? "error"
              : "invalid";
        const existing = nextRun.mutantsById[id];
        const updated: Mutant = {
          ...(existing ?? placeholderMutant(nextRun, id)),
          status: mappedStatus,
          reject_reason: reason,
          reject_stage: asString(data.stage) || undefined,
          reject_detail: asString(data.detail) || undefined,
          duplicate_of: asString(data.duplicate_of) || undefined,
        };
        nextRun = {
          ...nextRun,
          mutantsById: { ...nextRun.mutantsById, [id]: updated },
          mutantOrder: existing
            ? nextRun.mutantOrder
            : [...nextRun.mutantOrder, id],
        };
      }
      break;
    }

    case "mutant.killed": {
      const id = asString(data.id);
      if (id) {
        const existing = nextRun.mutantsById[id];
        const killedBy = asStringArray(data.killed_by);
        const testMs = asNullableNumber(data.test_ms) ?? undefined;
        const base = existing ?? placeholderMutant(nextRun, id);
        const updated: Mutant = {
          ...base,
          status: "killed",
          killed_by: killedBy.length > 0 ? killedBy : base.killed_by,
          test_ms: testMs ?? base.test_ms,
        };
        nextRun = {
          ...nextRun,
          mutantsById: { ...nextRun.mutantsById, [id]: updated },
          mutantOrder: existing
            ? nextRun.mutantOrder
            : [...nextRun.mutantOrder, id],
        };
      }
      break;
    }

    case "mutant.survived": {
      const id = asString(data.id);
      if (id) {
        const existing = nextRun.mutantsById[id];
        const testMs = asNullableNumber(data.test_ms) ?? undefined;
        const base = existing ?? placeholderMutant(nextRun, id);
        const updated: Mutant = {
          ...base,
          status: "survived",
          test_ms: testMs ?? base.test_ms,
        };
        const survivorIds = nextRun.survivorIds.includes(id)
          ? nextRun.survivorIds
          : [...nextRun.survivorIds, id];
        nextRun = {
          ...nextRun,
          mutantsById: { ...nextRun.mutantsById, [id]: updated },
          mutantOrder: existing
            ? nextRun.mutantOrder
            : [...nextRun.mutantOrder, id],
          survivorIds,
        };
      }
      break;
    }

    case "scent.updated": {
      const linesRaw = asRecord(data.lines);
      const nextScent = { ...nextRun.scentByLine };
      for (const [lineKey, val] of Object.entries(linesRaw)) {
        if (typeof val === "number" && Number.isFinite(val)) {
          nextScent[lineKey] = val;
        }
      }
      const maxScent = Math.max(
        0.1,
        ...Object.values(nextScent).filter((v) => Number.isFinite(v)),
      );
      nextRun = {
        ...nextRun,
        scentByLine: nextScent,
        maxScent,
        codeRows: mergeInferredRowsFromScent(nextRun.codeRows, nextScent),
      };
      break;
    }

    case "specialists.updated": {
      const weightsRaw = asRecord(data.weights);
      const nextWeights = { ...nextRun.specialistWeights };
      for (const [style, weight] of Object.entries(weightsRaw)) {
        if (typeof weight === "number" && Number.isFinite(weight)) {
          nextWeights[style] = weight;
        }
      }
      nextRun = {
        ...nextRun,
        specialistWeights: nextWeights,
      };
      break;
    }

    case "gen.finished": {
      const gen = Math.max(
        1,
        asNumber(data.generation, nextRun.currentGeneration || 1),
      );
      const prevGen = ensureGenerationSummary(nextRun.generations, gen);
      nextRun = {
        ...nextRun,
        currentGeneration: Math.max(nextRun.currentGeneration, gen),
        totalGenerationsSeen: Math.max(nextRun.totalGenerationsSeen, gen),
        generations: {
          ...nextRun.generations,
          [gen]: {
            ...prevGen,
            killed: asNumber(data.killed, prevGen.killed),
            survived: asNumber(data.survived, prevGen.survived),
            rejected: asNumber(data.rejected, prevGen.rejected),
            wallMs: asNullableNumber(data.wall_ms) ?? prevGen.wallMs,
            finished: true,
          },
        },
      };
      break;
    }

    case "cord.pulled": {
      const incomingSurvivors = asStringArray(data.survivor_ids);
      const mergedSurvivors = Array.from(
        new Set([...nextRun.survivorIds, ...incomingSurvivors]),
      );
      cordTriggeredNow = !nextRun.cordPulled && !silentAlarm;
      nextRun = {
        ...nextRun,
        cordPulled: true,
        cordPulledAt: nextRun.cordPulledAt ?? event.ts,
        survivorIds: mergedSurvivors,
        round: Math.max(nextRun.round, asNumber(data.round, nextRun.round)),
        stage: nextRun.stage === "escalated" ? "escalated" : "rework",
      };
      break;
    }

    case "rework.sent": {
      const orders = asStringArray(data.orders);
      nextRun = {
        ...nextRun,
        reworkOrders: orders.length > 0 ? orders : nextRun.reworkOrders,
      };
      break;
    }

    case "run.finished": {
      const rawVerdict = asString(data.verdict) as Verdict;
      const verdict = VALID_VERDICTS.has(rawVerdict)
        ? rawVerdict
        : nextRun.verdict;
      const metrics = parseMetrics(data.metrics, nextRun.metrics);
      const uncovered = asStringArray(data.uncovered);
      const orders = asStringArray(data.orders);

      let stage = nextRun.stage;
      let cordPulled = nextRun.cordPulled;
      if (verdict === "pass") {
        stage = "shipped";
      } else if (verdict === "cord") {
        stage = "rework";
        if (!cordPulled && !silentAlarm) {
          cordTriggeredNow = true;
        }
        cordPulled = true;
      } else if (verdict === "escalate") {
        stage = "escalated";
      }

      nextRun = {
        ...nextRun,
        verdict,
        inferenceMode: parseInferenceMode(
          data.inference_mode,
          nextRun.inferenceMode,
        ),
        metrics,
        uncoveredLines:
          uncovered.length > 0 ? uncovered : nextRun.uncoveredLines,
        message: asString(data.message, nextRun.message),
        reworkOrders: orders.length > 0 ? orders : nextRun.reworkOrders,
        round: Math.max(nextRun.round, asNumber(data.round, nextRun.round)),
        stage,
        cordPulled,
        finishedAt: event.ts,
      };
      break;
    }

    case "receipt.ready": {
      nextRun = {
        ...nextRun,
        receipt: {
          pathMd: typeof data.path_md === "string" ? data.path_md : null,
          pathJson: typeof data.path_json === "string" ? data.path_json : null,
        },
      };
      break;
    }
  }

  const nextRunOrder = isNewRun ? [...state.runOrder, runId] : state.runOrder;
  const nextRunsById = {
    ...state.runsById,
    [runId]: nextRun,
  };

  let nextActiveRunId = state.activeRunId;
  if (!nextActiveRunId || (isNewRun && followNewRun)) {
    nextActiveRunId = runId;
  }

  const nextCompare = autoFillCompareIds(
    state.compareRunIds,
    nextRunOrder,
    nextRunsById,
  );

  return {
    ...state,
    runsById: nextRunsById,
    runOrder: nextRunOrder,
    activeRunId: nextActiveRunId,
    compareRunIds: nextCompare,
    cordPullCounter: cordTriggeredNow
      ? state.cordPullCounter + 1
      : state.cordPullCounter,
    lastCordRunId: cordTriggeredNow ? runId : state.lastCordRunId,
  };
}

function autoFillCompareIds(
  current: [string | null, string | null],
  runOrder: string[],
  runsById: Record<string, RunState>,
): [string | null, string | null] {
  const validA = current[0] && runsById[current[0]] ? current[0] : null;
  const validB =
    current[1] && runsById[current[1]] && current[1] !== validA
      ? current[1]
      : null;

  if (validA && validB) {
    return [validA, validB];
  }

  const defaultPair = selectDefaultComparePair(runOrder, runsById);
  return [
    validA ?? defaultPair[0],
    validB ??
      (defaultPair[1] !== validA
        ? defaultPair[1]
        : defaultPair[0] !== validA
          ? defaultPair[0]
          : null),
  ];
}

export function selectDefaultComparePair(
  runOrder: string[],
  runsById: Record<string, RunState>,
): [string | null, string | null] {
  if (runOrder.length === 0) return [null, null];
  if (runOrder.length === 1) return [runOrder[0], null];

  // Prefer latest ultra=true vs latest ultra=false when both exist
  let latestUltra: string | null = null;
  let latestStandard: string | null = null;
  for (let i = runOrder.length - 1; i >= 0; i -= 1) {
    const id = runOrder[i];
    const run = runsById[id];
    if (!run) continue;
    if (run.ultra === true && !latestUltra) latestUltra = id;
    if (run.ultra === false && !latestStandard) latestStandard = id;
  }
  if (latestUltra && latestStandard && latestUltra !== latestStandard) {
    return [latestUltra, latestStandard];
  }

  // Otherwise pair the second-most-recent and most-recent runs
  return [runOrder[runOrder.length - 2], runOrder[runOrder.length - 1]];
}

function hydrateRunsList(state: DashboardState, raw: unknown): DashboardState {
  const root = asRecord(raw);
  const items = Array.isArray(raw)
    ? raw
    : Array.isArray(root.runs)
      ? root.runs
      : [];
  if (items.length === 0) return state;

  let nextRunsById = { ...state.runsById };
  let nextRunOrder = [...state.runOrder];

  for (const item of items) {
    const obj = asRecord(item);
    const runId = asString(obj.run_id ?? obj.id);
    if (!runId) continue;

    const existing = nextRunsById[runId];
    const base = existing ?? createEmptyRunState(runId, "history", true);

    const rawVerdict = asString(obj.verdict) as Verdict;
    const verdict = VALID_VERDICTS.has(rawVerdict) ? rawVerdict : base.verdict;
    const rawStage = asString(obj.stage) as TicketStage;
    let stage: TicketStage = VALID_STAGES.has(rawStage) ? rawStage : base.stage;
    if (!VALID_STAGES.has(rawStage) && verdict) {
      if (verdict === "pass") stage = "shipped";
      else if (verdict === "cord") stage = "rework";
      else if (verdict === "escalate") stage = "escalated";
    }

    const hunks = parseHunks(obj.hunks);
    const codeRows =
      hunks.length > 0 ? buildCodeRowsFromHunks(hunks) : base.codeRows;

    nextRunsById[runId] = {
      ...base,
      recorded: obj.recorded === true || base.recorded,
      repo: asString(obj.repo, base.repo),
      base: asString(obj.base, base.base),
      task: asString(obj.task, base.task),
      ultra: typeof obj.ultra === "boolean" ? obj.ultra : base.ultra,
      inferenceMode: parseInferenceMode(obj.inference_mode, base.inferenceMode),
      verdict,
      stage,
      cordPulled: base.cordPulled || verdict === "cord",
      metrics: parseMetrics(obj.metrics, base.metrics),
      round: Math.max(base.round, asNumber(obj.round, base.round)),
      startedAt:
        typeof obj.started_at === "string"
          ? pickEarlierIso(base.startedAt, obj.started_at)
          : typeof obj.ts === "string"
            ? pickEarlierIso(base.startedAt, obj.ts)
            : base.startedAt,
      finishedAt:
        typeof obj.finished_at === "string" ? obj.finished_at : base.finishedAt,
      hunks: hunks.length > 0 ? hunks : base.hunks,
      codeRows,
      needsHydration: codeRows.filter((r) => !r.inferred).length === 0,
    };

    if (!existing) {
      nextRunOrder.push(runId);
    }
  }

  const activeRunId =
    state.activeRunId ??
    (nextRunOrder.length > 0 ? nextRunOrder[nextRunOrder.length - 1] : null);

  return {
    ...state,
    runsById: nextRunsById,
    runOrder: nextRunOrder,
    activeRunId,
    compareRunIds: autoFillCompareIds(
      state.compareRunIds,
      nextRunOrder,
      nextRunsById,
    ),
  };
}

function hydrateRunDetail(
  state: DashboardState,
  runId: string,
  detail: unknown,
  source: RunSource,
): DashboardState {
  if (Array.isArray(detail)) {
    let next = state;
    for (const ev of detail) {
      if (isValidEventEnvelope(ev)) {
        next = applySingleEvent(next, ev, source, true, false);
      }
    }
    const hydratedRun = next.runsById[runId];
    if (hydratedRun) {
      next = {
        ...next,
        runsById: {
          ...next.runsById,
          [runId]: { ...hydratedRun, needsHydration: false },
        },
      };
    }
    return next;
  }

  const obj = asRecord(detail);
  let next = state;

  // Replay embedded events if present
  if (Array.isArray(obj.events)) {
    for (const ev of obj.events) {
      if (isValidEventEnvelope(ev)) {
        next = applySingleEvent(next, ev, source, true, false);
      }
    }
  }

  const existing =
    next.runsById[runId] ?? createEmptyRunState(runId, source, false);
  const startedData = asRecord(asRecord(obj.started).data);
  const hunks =
    parseHunks(obj.hunks).length > 0
      ? parseHunks(obj.hunks)
      : parseHunks(startedData.hunks);
  const explicitRows = parseExplicitCodeRows(obj.code_rows ?? obj.lines);
  const diffRows =
    typeof obj.diff === "string" ? parseUnifiedDiffToCodeRows(obj.diff) : [];

  const authoritativeRows =
    explicitRows.length > 0
      ? explicitRows
      : hunks.length > 0
        ? buildCodeRowsFromHunks(hunks)
        : diffRows.length > 0
          ? diffRows
          : existing.codeRows;

  const resultObj = asRecord(obj.result);
  const rawVerdict = asString(obj.verdict ?? resultObj.verdict) as Verdict;
  const verdict = VALID_VERDICTS.has(rawVerdict)
    ? rawVerdict
    : existing.verdict;
  const orders = asStringArray(obj.orders ?? resultObj.orders);
  const uncovered = asStringArray(obj.uncovered ?? resultObj.uncovered);

  let stage = existing.stage;
  if (verdict === "pass") stage = "shipped";
  else if (verdict === "cord") stage = "rework";
  else if (verdict === "escalate") stage = "escalated";

  const updatedRun: RunState = {
    ...existing,
    recorded:
      obj.recorded === true ||
      startedData.recorded === true ||
      existing.recorded,
    repo: asString(obj.repo ?? startedData.repo, existing.repo),
    base: asString(obj.base ?? startedData.base, existing.base),
    task: asString(obj.task ?? startedData.task, existing.task),
    ultra:
      typeof obj.ultra === "boolean"
        ? obj.ultra
        : typeof startedData.ultra === "boolean"
          ? startedData.ultra
          : existing.ultra,
    inferenceMode: parseInferenceMode(
      obj.inference_mode ??
        resultObj.inference_mode ??
        startedData.inference_mode,
      existing.inferenceMode,
    ),
    hunks: hunks.length > 0 ? hunks : existing.hunks,
    codeRows: authoritativeRows,
    verdict,
    stage,
    cordPulled: existing.cordPulled || verdict === "cord",
    metrics: parseMetrics(obj.metrics ?? resultObj.metrics, existing.metrics),
    reworkOrders: orders.length > 0 ? orders : existing.reworkOrders,
    uncoveredLines: uncovered.length > 0 ? uncovered : existing.uncoveredLines,
    message: asString(obj.message ?? resultObj.message, existing.message),
    needsHydration: false,
  };

  const nextRunOrder = next.runsById[runId]
    ? next.runOrder
    : [...next.runOrder, runId];
  const nextRunsById = {
    ...next.runsById,
    [runId]: updatedRun,
  };

  return {
    ...next,
    runsById: nextRunsById,
    runOrder: nextRunOrder,
    activeRunId: next.activeRunId ?? runId,
    compareRunIds: autoFillCompareIds(
      next.compareRunIds,
      nextRunOrder,
      nextRunsById,
    ),
  };
}

export function dashboardReducer(
  state: DashboardState,
  action: DashboardAction,
): DashboardState {
  switch (action.type) {
    case "EVENT_RECEIVED":
      return applySingleEvent(
        state,
        action.event,
        action.source ?? "live",
        action.silentAlarm ?? false,
        action.followNewRun ?? true,
      );

    case "EVENTS_BATCH_RECEIVED": {
      let next = state;
      for (const ev of action.events) {
        next = applySingleEvent(
          next,
          ev,
          action.source ?? "live",
          action.silentAlarm ?? false,
          action.selectLatest ?? true,
        );
      }
      return next;
    }

    case "HYDRATE_RUNS_LIST":
      return hydrateRunsList(state, action.runs);

    case "HYDRATE_RUN_DETAIL":
      return hydrateRunDetail(
        state,
        action.runId,
        action.detail,
        action.source ?? "history",
      );

    case "SELECT_ACTIVE_RUN":
      return {
        ...state,
        activeRunId: action.runId,
      };

    case "SET_COMPARE_RUNS": {
      const nextA =
        action.primaryRunId !== undefined
          ? action.primaryRunId
          : state.compareRunIds[0];
      const nextB =
        action.secondaryRunId !== undefined
          ? action.secondaryRunId
          : state.compareRunIds[1];
      return {
        ...state,
        compareRunIds: [nextA, nextB],
      };
    }

    case "CLEAR_FIXTURE_RUNS": {
      const nextRunsById: Record<string, RunState> = {};
      const nextRunOrder: string[] = [];
      for (const id of state.runOrder) {
        const run = state.runsById[id];
        if (run && run.source !== "fixture") {
          nextRunsById[id] = run;
          nextRunOrder.push(id);
        }
      }
      const nextActive =
        state.activeRunId && nextRunsById[state.activeRunId]
          ? state.activeRunId
          : nextRunOrder.length > 0
            ? nextRunOrder[nextRunOrder.length - 1]
            : null;
      return {
        ...state,
        runsById: nextRunsById,
        runOrder: nextRunOrder,
        activeRunId: nextActive,
        compareRunIds: autoFillCompareIds(
          [
            state.compareRunIds[0] && nextRunsById[state.compareRunIds[0]]
              ? state.compareRunIds[0]
              : null,
            state.compareRunIds[1] && nextRunsById[state.compareRunIds[1]]
              ? state.compareRunIds[1]
              : null,
          ],
          nextRunOrder,
          nextRunsById,
        ),
      };
    }

    case "RESET_ALL":
      return createInitialDashboardState();
  }
}

export function selectLineStatus(run: RunState | null): LineStatus {
  if (!run) return "IDLE";
  if (run.verdict === "escalate" || run.stage === "escalated")
    return "ESCALATED";
  if (run.verdict === "unverified") return "UNVERIFIED";
  if (run.cordPulled || run.verdict === "cord") return "STOPPED";
  if (run.verdict === "pass" || run.stage === "shipped") return "SHIPPED";
  return "RUNNING";
}

export type RejectionKind = "duplicate" | "equivalent" | "truncated" | "failed";

const STAGE_LABELS: Record<string, string> = {
  generation: "generation",
  site: "site selection",
  ast: "AST validation",
  deduplication: "deduplication",
  equivalence: "equivalence check",
  execution: "test execution",
};

/** Explain why an attempt never reached a test verdict. Null when it was not rejected. */
export function describeRejection(
  mutant: Mutant,
): { kind: RejectionKind; label: string } | null {
  if (!["invalid", "equivalent", "error"].includes(mutant.status)) return null;
  const { reject_stage: stage, reject_detail: detail } = mutant;
  if (detail === "duplicate") {
    return {
      kind: "duplicate",
      label: mutant.duplicate_of
        ? `Duplicate of ${mutant.duplicate_of}`
        : "Duplicate of an earlier patch",
    };
  }
  if (mutant.status === "equivalent") {
    return { kind: "equivalent", label: "Judged equivalent" };
  }
  const where = stage ? ` during ${STAGE_LABELS[stage] ?? stage}` : "";
  if (detail === "truncated") {
    return { kind: "truncated", label: `Model output truncated${where}` };
  }
  const why = detail ? `: ${detail.replace(/_/g, " ")}` : "";
  return { kind: "failed", label: `Rejected${where}${why}` };
}

export function selectRejectionCounts(
  run: RunState | null,
): Record<RejectionKind, number> {
  const counts = { duplicate: 0, equivalent: 0, truncated: 0, failed: 0 };
  for (const id of run?.mutantOrder ?? []) {
    const mutant = run?.mutantsById[id];
    const rejection = mutant && describeRejection(mutant);
    if (rejection) counts[rejection.kind] += 1;
  }
  return counts;
}

export interface LineageLink {
  id: string;
  parentIds: string[];
  mutant: Mutant | null;
}

/** Attempts bred from survivors, including those that failed before proposing a patch. */
export function selectLineage(run: RunState | null): LineageLink[] {
  if (!run) return [];
  const ids = new Set([...Object.keys(run.scheduledJobs), ...run.mutantOrder]);
  return Array.from(ids)
    .map((id) => {
      const mutant = run.mutantsById[id] ?? null;
      const parentIds = mutant?.parent_ids.length
        ? mutant.parent_ids
        : (run.scheduledJobs[id]?.parent_ids ?? []);
      return { id, parentIds, mutant };
    })
    .filter((link) => link.parentIds.length > 0);
}

export function selectMutantCounts(run: RunState | null): {
  total: number;
  proposed: number;
  killed: number;
  survived: number;
  rejected: number;
  valid: number;
} {
  if (!run) {
    return {
      total: 0,
      proposed: 0,
      killed: 0,
      survived: 0,
      rejected: 0,
      valid: 0,
    };
  }
  let proposed = 0;
  let killed = 0;
  let survived = 0;
  let rejected = 0;

  for (const id of run.mutantOrder) {
    const m = run.mutantsById[id];
    if (!m) continue;
    if (m.status === "proposed") proposed += 1;
    else if (m.status === "killed") killed += 1;
    else if (m.status === "survived") survived += 1;
    else rejected += 1;
  }

  if (run.metrics && run.mutantOrder.length === 0) {
    return {
      total: run.metrics.attacks,
      proposed: 0,
      killed: run.metrics.killed,
      survived: run.metrics.survived,
      rejected: run.metrics.rejected,
      valid: run.metrics.valid,
    };
  }

  return {
    total: run.mutantOrder.length,
    proposed,
    killed,
    survived,
    rejected,
    valid: killed + survived,
  };
}

export interface SessionYieldSummary {
  evaluatedRuns: number;
  passedRuns: number;
  firstPassRuns: number;
  firstPassCandidates: number;
  yieldPercent: number | null;
}

export function selectSessionYield(
  state: DashboardState,
  filterSource?: RunSource,
): SessionYieldSummary {
  let evaluatedRuns = 0;
  let passedRuns = 0;
  let firstPassRuns = 0;
  let firstPassCandidates = 0;

  for (const id of state.runOrder) {
    const run = state.runsById[id];
    if (!run || !run.verdict || run.verdict === "unverified") continue;
    if (filterSource && run.source !== filterSource) continue;

    evaluatedRuns += 1;
    if (run.verdict === "pass") {
      passedRuns += 1;
    }
    if (run.round <= 1) {
      firstPassCandidates += 1;
      if (run.verdict === "pass") {
        firstPassRuns += 1;
      }
    }
  }

  const denom = firstPassCandidates > 0 ? firstPassCandidates : evaluatedRuns;
  const num = firstPassCandidates > 0 ? firstPassRuns : passedRuns;

  return {
    evaluatedRuns,
    passedRuns,
    firstPassRuns,
    firstPassCandidates,
    yieldPercent: denom > 0 ? (num / denom) * 100 : null,
  };
}

export interface HonestMetricDisplay {
  value: string;
  detail: string;
  measured: boolean;
}

/**
 * Formats USD cost strictly without simulated claims.
 * Only reports USD when inferenceMode === "live", source !== "fixture", and cost_usd is a finite number.
 */
export function formatHonestCost(run: RunState | null): HonestMetricDisplay {
  if (!run) {
    return { value: "—", detail: "no active run", measured: false };
  }
  if (run.source === "fixture") {
    return {
      value: "N/A",
      detail: "fixture replay (unbilled)",
      measured: false,
    };
  }
  if (run.inferenceMode === "mock") {
    return {
      value: "N/A",
      detail: "mock inference (no live spend)",
      measured: false,
    };
  }
  const cost = run.metrics?.cost_usd;
  if (
    run.inferenceMode === "live" &&
    typeof cost === "number" &&
    Number.isFinite(cost)
  ) {
    const formatted =
      cost < 0.01 && cost > 0 ? `$${cost.toFixed(4)}` : `$${cost.toFixed(3)}`;
    return { value: formatted, detail: "live Fireworks usage", measured: true };
  }
  return { value: "N/A", detail: "unmeasured", measured: false };
}

/**
 * Formats open-model share strictly without simulated claims.
 */
export function formatHonestOpenShare(
  run: RunState | null,
): HonestMetricDisplay {
  if (!run) {
    return { value: "—", detail: "no active run", measured: false };
  }
  if (run.source === "fixture") {
    return { value: "N/A", detail: "fixture replay", measured: false };
  }
  if (run.inferenceMode === "mock") {
    return { value: "N/A", detail: "mock inference", measured: false };
  }
  const share = run.metrics?.open_model_share;
  if (
    run.inferenceMode === "live" &&
    typeof share === "number" &&
    Number.isFinite(share)
  ) {
    const pct = share <= 1 ? share * 100 : share;
    return {
      value: `${pct.toFixed(1)}%`,
      detail: "live open-model calls",
      measured: true,
    };
  }
  return { value: "N/A", detail: "unmeasured", measured: false };
}

export function selectElapsedMs(
  run: RunState | null,
  nowMs?: number,
): number | null {
  if (!run) return null;
  if (typeof run.metrics?.wall_ms === "number" && run.metrics.wall_ms > 0) {
    return run.metrics.wall_ms;
  }
  if (!run.startedAt) return null;
  const start = Date.parse(run.startedAt);
  if (!Number.isFinite(start)) return null;
  const endIso = run.finishedAt ?? run.updatedAt;
  if (run.finishedAt && endIso) {
    const end = Date.parse(endIso);
    if (Number.isFinite(end)) return Math.max(0, end - start);
  }
  if (typeof nowMs === "number") {
    return Math.max(0, nowMs - start);
  }
  if (endIso) {
    const end = Date.parse(endIso);
    if (Number.isFinite(end)) return Math.max(0, end - start);
  }
  return 0;
}
