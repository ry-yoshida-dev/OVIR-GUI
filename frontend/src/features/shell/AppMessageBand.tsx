import type { ReactNode } from "react";
import type { UploadProgress } from "@/features/media/useMediaUpload";
import type { AppMessages } from "@/state/useAppMessages";

interface AppMessageBandProps {
  readonly messages: AppMessages;
  readonly upload: UploadProgress | null;
}

/**
 * Messages in the free part of the tab band: what just happened, the running upload, and a problem until dismissed.
 */
export function AppMessageBand({ messages, upload }: AppMessageBandProps): ReactNode {
  const { passing, warning, dismissWarning } = messages;
  return (
    <div className="app-messages">
      <span className="passing-message" role="status" title={passing ?? undefined}>
        {passing}
      </span>
      {upload !== null && (
        <span className="upload-progress">
          Uploading {upload.done}/{upload.total}
          <span
            className="progress-bar"
            role="progressbar"
            aria-label="Upload"
            aria-valuemin={0}
            aria-valuemax={upload.total}
            aria-valuenow={upload.done}
          >
            <div style={{ width: `${(100 * upload.done) / Math.max(1, upload.total)}%` }} />
          </span>
        </span>
      )}
      {warning !== null && (
        <span className="app-warning" role="alert">
          <span className="app-warning-text" title={warning}>
            {warning}
          </span>
          <button className="ghost icon" title="Dismiss" aria-label="Dismiss the warning" onClick={dismissWarning}>
            ✕
          </button>
        </span>
      )}
    </div>
  );
}
