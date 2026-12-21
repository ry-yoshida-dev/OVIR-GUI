import type { ReactElement } from "react";
import type { ExportActivity } from "@/api/types";
import { useRemainingTime } from "@/behaviors/useRemainingTime";

interface ExportProgressProps {
  readonly activity: ExportActivity;
  readonly onCancel: () => void;
}

/**
 * Stands in for the Export button while its export is written: how far it is, e.g. "Copying 37/67 · 2 min left",
 * and Cancel, which removes the files the export created.
 */
export function ExportProgress({ activity, onCancel }: ExportProgressProps): ReactElement {
  const { title, processed_count: count, total_count: total, is_cancelling: isCancelling } = activity;
  const remaining = useRemainingTime(count, total ?? 0, title);
  const isCounted = count !== null && total !== null && total > 0;
  const fraction = isCounted ? Math.min(1, count / total) : null;
  const text = isCancelling
    ? "Cancelling…"
    : `${title}${isCounted ? ` ${count}/${total}` : "…"}${remaining === null ? "" : ` · ${remaining}`}`;
  return (
    <span className="export-progress">
      <span
        className={`progress-bar${fraction === null || isCancelling ? " indeterminate" : ""}`}
        role="progressbar"
        aria-label={text}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={fraction === null ? undefined : Math.round(100 * fraction)}
      >
        <div style={{ width: fraction === null ? undefined : `${100 * fraction}%` }} />
      </span>
      <span className="export-progress-text">{text}</span>
      <button
        className="small"
        disabled={isCancelling}
        onClick={onCancel}
        title={isCancelling ? "The export stops at the next picture" : "Stop the export and remove the files it created"}
      >
        Cancel
      </button>
    </span>
  );
}
