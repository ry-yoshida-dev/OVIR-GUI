import { useEffect, useState, useSyncExternalStore } from "react";
import type { WorkspaceState } from "@/api/types";
import { type InferenceProgress, inferenceProgressOf } from "@/domain/inferenceProgress";
import { ProgressPace, remainingTimeText } from "@/domain/progressPace";

type ProgressSource = Readonly<Pick<WorkspaceState, "activity" | "progress" | "background_progress">>;

/** The page's own title, which the progress is put in front of. */
const PAGE_TITLE = document.title;

/** Keeps the time left of the running inference for the components that show it. */
class RemainingTimeStore {
  private readonly pace = new ProgressPace();
  private text: string | null = null;
  private isBackground = false;
  private readonly listeners = new Set<() => void>();

  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  readonly snapshot = (): string | null => this.text;

  observe(count: number | null, total: number, isBackground: boolean, at: number): void {
    if (count === null || isBackground !== this.isBackground) this.pace.reset();
    this.isBackground = isBackground;
    if (count !== null && count > 0) this.pace.record(count, total, at);
    const remaining = this.pace.remainingMilliseconds();
    const text = remaining === null ? null : remainingTimeText(remaining);
    if (text === this.text) return;
    this.text = text;
    for (const listener of this.listeners) listener();
  }
}

export interface ShownInferenceProgress {
  readonly progress: InferenceProgress | null;
  /** E.g. "3 min left", or null until it can be told. */
  readonly remaining: string | null;
  /** Cancels the run without saying in the tab's title that it is done. */
  readonly cancel: () => void;
}

/**
 * Progress of the running inference with the time it still takes, also shown in the title of the browser's tab;
 * a run that ends while the tab is in the background leaves "Done" there until the tab is shown again.
 */
export function useInferenceProgress(source: ProgressSource, onCancel: () => void): ShownInferenceProgress {
  const progress = inferenceProgressOf(source);
  const running = source.progress ?? source.background_progress;
  const isBackground = source.progress === null;
  const count = running?.processed_count ?? null;
  const total = running?.total_count ?? 0;
  const [store] = useState(() => new RemainingTimeStore());
  const [isCancelled, setIsCancelled] = useState(false);
  const remaining = useSyncExternalStore(store.subscribe, store.snapshot);

  useEffect(() => store.observe(count, total, isBackground, Date.now()), [store, count, total, isBackground]);

  const isRunning = running !== null;
  const countText = progress?.count ?? null;
  const [wasRunning, setWasRunning] = useState(isRunning);
  if (wasRunning !== isRunning) {
    setWasRunning(isRunning);
    if (isRunning) setIsCancelled(false);
  }
  const [isDoneUnseen, setIsDoneUnseen] = useState(false);
  if (wasRunning && !isRunning && !isCancelled && document.hidden && !isDoneUnseen) setIsDoneUnseen(true);
  if (isRunning && isDoneUnseen) setIsDoneUnseen(false);

  useEffect(() => {
    if (!isDoneUnseen) return;
    const onVisibilityChange = () => {
      if (!document.hidden) setIsDoneUnseen(false);
    };
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => document.removeEventListener("visibilitychange", onVisibilityChange);
  }, [isDoneUnseen]);

  useEffect(() => {
    if (countText !== null) document.title = `${countText}${remaining === null ? "" : ` · ${remaining}`} – ${PAGE_TITLE}`;
    else document.title = isDoneUnseen ? `Done – ${PAGE_TITLE}` : PAGE_TITLE;
  }, [countText, remaining, isDoneUnseen]);

  const cancel = () => {
    setIsCancelled(true);
    onCancel();
  };
  return { progress, remaining, cancel };
}
