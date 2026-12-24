import type { ReactElement } from "react";
import type { InferenceProgress } from "@/domain/inferenceProgress";

interface InferProgressProps {
  readonly progress: InferenceProgress | null;
  /** E.g. "3 min left", shown after the count. */
  readonly remaining: string | null;
  readonly onCancel: () => void;
}

const IDLE_LABEL = "Not running";

/**
 * Progress bar, what runs and Cancel, shown empty with Cancel disabled while nothing runs, so that the footer keeps its
 * look and the Infer button does not move when inference starts or ends.
 */
export function InferProgress({ progress, remaining, onCancel }: InferProgressProps): ReactElement {
  if (progress === null) {
    return (
      <div className="infer-progress idle">
        <div className="progress-bar" role="progressbar" aria-label={IDLE_LABEL} aria-valuemin={0} aria-valuemax={100} aria-valuenow={0}>
          <div style={{ width: 0 }} />
        </div>
        <div className="infer-progress-row">
          <span className="infer-progress-label">{IDLE_LABEL}</span>
          <button className="small" disabled>
            Cancel
          </button>
        </div>
      </div>
    );
  }
  const { label, count, fraction, isBackground } = progress;
  return (
    <div className="infer-progress">
      <div
        className={`progress-bar${fraction === null ? " indeterminate" : ""}`}
        role="progressbar"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={fraction === null ? undefined : Math.round(100 * fraction)}
      >
        <div style={{ width: fraction === null ? undefined : `${100 * fraction}%` }} />
      </div>
      <div className="infer-progress-row">
        <span
          className="infer-progress-label"
          title={
            isBackground
              ? `${label}\nAuto inference fills in results while you work; choose its scope in the settings next to Infer.`
              : label
          }
        >
          {label}
        </span>
        {count !== null && (
          <span className="infer-progress-count">{remaining === null ? count : `${count} · ${remaining}`}</span>
        )}
        <button className="small" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}
