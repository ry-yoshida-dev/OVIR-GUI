import { useEffect, useState } from "react";
import type { WorkspaceState } from "@/api/types";
import { showTabIconMark } from "@/behaviors/tabIconMark";
import { useRemainingTime } from "@/behaviors/useRemainingTime";
import { type InferenceProgress, inferenceProgressOf } from "@/domain/inferenceProgress";

type ProgressSource = Readonly<Pick<WorkspaceState, "activity" | "progress" | "background_progress">>;

/** The page's own title, which the progress is put in front of. */
const PAGE_TITLE = document.title;

export interface ShownInferenceProgress {
  readonly progress: InferenceProgress | null;
  /** E.g. "3 min left", or null until it can be told. */
  readonly remaining: string | null;
  /** Cancels the run without marking the tab's icon as done. */
  readonly cancel: () => void;
}

/**
 * Progress of the running inference with the time it still takes, also shown in the title of the browser's tab;
 * a run that ends while the tab is in the background marks the tab's icon with a dot until the tab is shown again.
 */
export function useInferenceProgress(source: ProgressSource, onCancel: () => void): ShownInferenceProgress {
  const progress = inferenceProgressOf(source);
  const running = source.progress ?? source.background_progress;
  const isBackground = source.progress === null;
  const count = running?.processed_count ?? null;
  const total = running?.total_count ?? 0;
  const [isCancelled, setIsCancelled] = useState(false);
  const remaining = useRemainingTime(count, total, isBackground ? "background" : "foreground");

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
    else document.title = PAGE_TITLE;
  }, [countText, remaining]);

  useEffect(() => {
    showTabIconMark(isDoneUnseen);
  }, [isDoneUnseen]);

  const cancel = () => {
    setIsCancelled(true);
    onCancel();
  };
  return { progress, remaining, cancel };
}
