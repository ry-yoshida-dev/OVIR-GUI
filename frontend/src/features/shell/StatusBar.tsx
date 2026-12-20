import { api } from "@/api/client";
import type { WorkspaceState } from "@/api/types";

interface StatusBarProps {
  readonly state: WorkspaceState;
  readonly localMessage: string | null;
  readonly upload: { done: number; total: number } | null;
}

export function StatusBar({ state, localMessage, upload }: StatusBarProps) {
  // The progress of inference is shown under the Infer button; what remains here is the writing of an export.
  const isInferring = state.progress !== null || state.background_progress !== null;
  const isExporting = state.export_activity !== "";
  return (
    <div className="statusbar">
      <span className="message" role="status" title={localMessage ?? state.status.message}>
        {localMessage ?? state.status.message}
      </span>
      {state.summary !== "" && (
        <span className="summary" title={state.summary}>
          {state.summary}
        </span>
      )}
      {upload !== null && (
        <span className="progress">
          Uploading {upload.done}/{upload.total}
          <span className="progress-bar">
            <div style={{ width: `${(100 * upload.done) / Math.max(1, upload.total)}%` }} />
          </span>
        </span>
      )}
      {isExporting && (
        <span className="progress">
          <span className="muted progress-activity" title={state.export_activity}>
            {state.export_activity}
          </span>
          <span className="progress-bar indeterminate">
            <div />
          </span>
        </span>
      )}
      {state.last_export !== null && !isInferring && !isExporting && (
        <a href={api.exportDownloadUrl} title={`Download ${state.last_export.output_directory} as a ZIP file`}>
          Download last export
        </a>
      )}
    </div>
  );
}
