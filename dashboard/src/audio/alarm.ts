const MUTE_STORAGE_KEY = "andon.dashboard.muted";

export function readInitialMuted(): boolean {
  try {
    if (typeof window === "undefined" || !window.localStorage) return false;
    return window.localStorage.getItem(MUTE_STORAGE_KEY) === "1";
  } catch {
    return false;
  }
}

export function persistMuted(muted: boolean): void {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem(MUTE_STORAGE_KEY, muted ? "1" : "0");
    }
  } catch {
    // Ignore storage errors in restricted contexts
  }
}

export function playCordPullAlarm(): void {
  try {
    if (typeof window === "undefined") return;
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!AudioCtx) return;

    const ctx = new AudioCtx();
    const now = ctx.currentTime;

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.exponentialRampToValueAtTime(0.08, now + 0.02);
    gain.gain.setValueAtTime(0.08, now + 0.16);
    gain.gain.exponentialRampToValueAtTime(0.06, now + 0.19);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.36);
    gain.connect(ctx.destination);

    const osc = ctx.createOscillator();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(540, now);
    osc.frequency.setValueAtTime(410, now + 0.17);
    osc.connect(gain);

    osc.start(now);
    osc.stop(now + 0.37);
    osc.onended = () => {
      void ctx.close().catch(() => undefined);
    };
  } catch {
    // Ignore audio errors when autoplay policy blocks playback or in jsdom
  }
}
