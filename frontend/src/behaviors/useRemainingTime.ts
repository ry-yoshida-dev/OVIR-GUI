import { useEffect, useState, useSyncExternalStore } from "react";
import { ProgressPace, remainingTimeText } from "@/domain/progressPace";

/** Keeps the time left of a running count for the components that show it. */
class RemainingTimeStore {
  private readonly pace = new ProgressPace();
  private text: string | null = null;
  private run = "";
  private readonly listeners = new Set<() => void>();

  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  readonly snapshot = (): string | null => this.text;

  observe(count: number | null, total: number, run: string, at: number): void {
    if (count === null || run !== this.run) this.pace.reset();
    this.run = run;
    if (count !== null && count > 0) this.pace.record(count, total, at);
    const remaining = this.pace.remainingMilliseconds();
    const text = remaining === null ? null : remainingTimeText(remaining);
    if (text === this.text) return;
    this.text = text;
    for (const listener of this.listeners) listener();
  }
}

/**
 * Time a running count still takes, e.g. "3 min left", or null until it can be told; another `run` (a stage of an
 * export, or background instead of foreground inference) starts measuring anew.
 */
export function useRemainingTime(count: number | null, total: number, run: string): string | null {
  const [store] = useState(() => new RemainingTimeStore());
  const remaining = useSyncExternalStore(store.subscribe, store.snapshot);
  useEffect(() => store.observe(count, total, run, Date.now()), [store, count, total, run]);
  return remaining;
}
