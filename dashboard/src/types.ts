export const ATTACK_STYLES = [
  "boundary",
  "arithmetic",
  "logic",
  "state",
  "guard",
  "time",
  "null",
] as const;

export type AttackStyle = (typeof ATTACK_STYLES)[number];

export type MutantStatus =
  "proposed" | "invalid" | "equivalent" | "killed" | "survived" | "error";

export type Verdict = "pass" | "cord" | "escalate" | "unverified";

export type TicketStage =
  "intake" | "assembly" | "inspection" | "rework" | "shipped" | "escalated";

export type InferenceMode = "mock" | "live" | "unknown";

export type RunSource = "live" | "history" | "fixture";

export type ConnectionState =
  "connecting" | "connected" | "reconnecting" | "offline" | "paused";

export const EVENT_TYPES = [
  "run.started",
  "ticket.stage",
  "gen.started",
  "mutant.proposed",
  "mutant.rejected",
  "mutant.killed",
  "mutant.survived",
  "scent.updated",
  "specialists.updated",
  "gen.finished",
  "cord.pulled",
  "rework.sent",
  "run.finished",
  "receipt.ready",
] as const;

export type EventType = (typeof EVENT_TYPES)[number];

export interface Hunk {
  file: string;
  start: number;
  end: number;
  text: string;
}

export interface Mutant {
  id: string;
  generation: number;
  parent_ids: string[];
  style: AttackStyle | string;
  file: string;
  line_start: number;
  line_end: number;
  original: string;
  replacement: string;
  rationale: string;
  status: MutantStatus;
  killed_by: string[];
  latency_ms: number;
  test_ms?: number;
  reject_reason?: string;
  reject_stage?: string;
  reject_detail?: string;
  duplicate_of?: string;
}

/** A generation slot, recorded before its mutation exists. */
export interface ScheduledJob {
  id: string;
  generation: number;
  target: string;
  style: string;
  parent_ids: string[];
}

export interface EventEnvelope<TData = Record<string, unknown>> {
  ts: string;
  run_id: string;
  seq: number;
  type: EventType;
  data: TData;
}

export interface Metrics {
  attacks: number;
  valid: number;
  killed: number;
  survived: number;
  rejected: number;
  wall_ms: number;
  model_calls: number;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  cost_usd: number | null;
  open_model_share: number | null;
  phase_ms?: Record<string, number>;
  max_concurrency?: number;
}

export interface CodeRow {
  key: string; // `${file}:${line}`
  file: string;
  line: number;
  text: string;
  hunkIndex: number;
  inferred?: boolean;
}

export interface GenerationSummary {
  generation: number;
  population: number;
  targetLines: string[];
  killed: number;
  survived: number;
  rejected: number;
  wallMs: number | null;
  finished: boolean;
}

export interface ReceiptPaths {
  pathMd: string | null;
  pathJson: string | null;
}

export type LineStatus =
  "IDLE" | "RUNNING" | "STOPPED" | "ESCALATED" | "UNVERIFIED" | "SHIPPED";

export interface RunState {
  runId: string;
  source: RunSource;
  recorded?: boolean;
  repo: string;
  base: string;
  task: string;
  ultra: boolean | null;
  inferenceMode: InferenceMode;
  ticketId: string;
  stage: TicketStage;
  round: number;
  changedLinesCount: number;
  hunks: Hunk[];
  codeRows: CodeRow[];
  currentGeneration: number;
  totalGenerationsSeen: number;
  generations: Record<number, GenerationSummary>;
  mutantsById: Record<string, Mutant>;
  mutantOrder: string[];
  scheduledJobs: Record<string, ScheduledJob>;
  scentByLine: Record<string, number>;
  maxScent: number;
  specialistWeights: Record<string, number>;
  cordPulled: boolean;
  cordPulledAt: string | null;
  survivorIds: string[];
  reworkOrders: string[];
  verdict: Verdict | null;
  metrics: Metrics | null;
  uncoveredLines: string[];
  message: string;
  receipt: ReceiptPaths | null;
  startedAt: string | null;
  updatedAt: string | null;
  finishedAt: string | null;
  lastSeq: number;
  seqGapCount: number;
  eventCount: number;
  processedSeqs: Record<number, true>;
  needsHydration: boolean;
}

export interface DashboardState {
  runsById: Record<string, RunState>;
  runOrder: string[];
  activeRunId: string | null;
  compareRunIds: [string | null, string | null];
  cordPullCounter: number;
  lastCordRunId: string | null;
}
