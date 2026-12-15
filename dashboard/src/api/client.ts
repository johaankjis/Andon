import { ConnectionState, EVENT_TYPES, EventEnvelope } from "../types";
import { isValidEventEnvelope } from "../state/reducer";

export function resolveApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    const params = new URLSearchParams(window.location.search);
    const fromQuery = params.get("api");
    if (fromQuery !== null) {
      return fromQuery.replace(/\/+$/, "");
    }
  }

  const envUrl = import.meta.env?.VITE_ANDON_API_URL;
  if (typeof envUrl === "string" && envUrl.trim().length > 0) {
    return envUrl.trim().replace(/\/+$/, "");
  }

  if (typeof window !== "undefined" && window.location.port === "8787") {
    return "";
  }

  return "http://localhost:8787";
}

export function parseSseEventPayload(rawData: string): EventEnvelope | null {
  if (!rawData || typeof rawData !== "string") return null;
  try {
    const parsed: unknown = JSON.parse(rawData);
    if (isValidEventEnvelope(parsed)) {
      return parsed;
    }
    if (
      parsed &&
      typeof parsed === "object" &&
      "event" in parsed &&
      isValidEventEnvelope((parsed as { event: unknown }).event)
    ) {
      return (parsed as { event: EventEnvelope }).event;
    }
    return null;
  } catch {
    return null;
  }
}

export interface EventStreamOptions {
  baseUrl: string;
  onEvent: (event: EventEnvelope) => void;
  onStatusChange: (status: ConnectionState) => void;
}

export function connectEventStream(options: EventStreamOptions): () => void {
  const { baseUrl, onEvent, onStatusChange } = options;
  if (typeof EventSource === "undefined") {
    onStatusChange("offline");
    return () => undefined;
  }

  let disposed = false;
  let es: EventSource | null = null;
  let retryTimer: ReturnType<typeof setTimeout> | null = null;
  let attempt = 0;

  const streamUrl = `${baseUrl}/events/stream`;

  const handleMessage = (ev: MessageEvent) => {
    if (disposed) return;
    if (typeof ev.data !== "string") return;
    const envelope = parseSseEventPayload(ev.data);
    if (envelope) {
      onStatusChange("connected");
      onEvent(envelope);
    }
  };

  const openStream = () => {
    if (disposed) return;
    onStatusChange(attempt === 0 ? "connecting" : "reconnecting");

    try {
      es = new EventSource(streamUrl);
    } catch {
      onStatusChange("offline");
      return;
    }

    es.onopen = () => {
      if (disposed) return;
      attempt = 0;
      onStatusChange("connected");
    };

    es.onmessage = handleMessage;
    for (const eventName of [...EVENT_TYPES, "event"]) {
      es.addEventListener(eventName, handleMessage as EventListener);
    }

    es.onerror = () => {
      if (disposed) return;
      // Native EventSource automatically retries when readyState === CONNECTING (0).
      // If it transitioned to CLOSED (2) or failed initially, manage clean backoff.
      if (!es || es.readyState === EventSource.CLOSED) {
        if (es) {
          es.close();
          es = null;
        }
        attempt += 1;
        onStatusChange(attempt >= 2 ? "offline" : "reconnecting");
        const delayMs = Math.min(
          8000,
          1200 * Math.pow(1.6, Math.min(attempt, 4)),
        );
        retryTimer = setTimeout(openStream, delayMs);
      } else {
        attempt += 1;
        onStatusChange(attempt >= 2 ? "offline" : "reconnecting");
      }
    };
  };

  openStream();

  return () => {
    disposed = true;
    if (retryTimer) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }
    if (es) {
      es.close();
      es = null;
    }
  };
}

export async function fetchRunsList(
  baseUrl: string,
  signal?: AbortSignal,
): Promise<unknown> {
  const res = await fetch(`${baseUrl}/runs`, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(`GET /runs failed with status ${res.status}`);
  }
  return res.json();
}

export async function fetchRunDetail(
  baseUrl: string,
  runId: string,
  signal?: AbortSignal,
): Promise<unknown> {
  const res = await fetch(`${baseUrl}/runs/${encodeURIComponent(runId)}`, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) {
    throw new Error(`GET /runs/${runId} failed with status ${res.status}`);
  }
  return res.json();
}
