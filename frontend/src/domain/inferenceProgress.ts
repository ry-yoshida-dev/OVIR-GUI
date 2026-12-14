import type { Progress, WorkspaceState } from "@/api/types";

/** `fraction` is null until the first pictures are done, while the model loads or the first batch runs. */
export interface InferenceProgress {
  readonly label: string;
  readonly count: string | null;
  readonly fraction: number | null;
  readonly isBackground: boolean;
}

type ProgressSource = Readonly<Pick<WorkspaceState, "activity" | "progress" | "background_progress">>;

/** Progress of the running inference, the one the user asked for before the automatic one; null while none runs. */
export function inferenceProgressOf({ activity, progress, background_progress }: ProgressSource): InferenceProgress | null {
  const running: Progress | null = progress ?? background_progress;
  if (running === null) return null;
  const isBackground = progress === null;
  if (running.processed_count === 0)
    return { label: activity === "" ? running.title : activity, count: null, fraction: null, isBackground };
  return {
    label: running.title,
    count: `${running.processed_count}/${running.total_count}`,
    fraction: Math.min(1, running.processed_count / Math.max(1, running.total_count)),
    isBackground,
  };
}
