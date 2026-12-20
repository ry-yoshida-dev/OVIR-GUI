import type { WorkspaceState } from "@/api/types";

/**
 * Why the controls that wait for the running job are disabled, to show on them; null while nothing runs.
 * An export holds them as long as an inference does, and the export names itself while it writes.
 */
export function busyReasonOf(state: Pick<WorkspaceState, "is_busy" | "export_progress">): string | null {
  if (!state.is_busy) return null;
  return state.export_progress === null ? "Wait for the inference to end, or cancel it" : "Wait for the export to end, or cancel it";
}
