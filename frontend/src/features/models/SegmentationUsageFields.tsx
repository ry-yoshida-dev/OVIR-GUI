import type { SegmentationTargetValue, SegmentationUsage } from "@/api/types";

interface SegmentationUsageFieldsProps {
  readonly usage: SegmentationUsage;
  readonly isDisabled: boolean;
  /** `isTracking` is null when only the target changes, which keeps the last choice of a target that can be tracked. */
  readonly onChange: (target: SegmentationTargetValue, isTracking: boolean | null) => void;
}

/**
 * Rows of the model settings choosing what a segmentation model segments and whether it follows objects through
 * videos. Choices the model cannot run stay visible but disabled.
 */
export function SegmentationUsageFields({ usage, isDisabled, onChange }: SegmentationUsageFieldsProps) {
  const isTrackingDisabled = isDisabled || !usage.is_tracking_available;
  return (
    <>
      <span>Target</span>
      <select
        value={usage.target}
        disabled={isDisabled}
        title="What is segmented; choices this model cannot run are disabled"
        aria-label="Target"
        onChange={(event) => {
          const chosen = usage.targets.find((entry) => entry.value === event.target.value);
          if (chosen !== undefined) onChange(chosen.value, null);
        }}
      >
        {usage.targets.map((entry) => (
          <option key={entry.value} value={entry.value} disabled={!entry.is_available}>
            {entry.title}
          </option>
        ))}
      </select>
      <span>Video</span>
      <label
        className={isTrackingDisabled ? "is-unavailable" : undefined}
        title={
          usage.is_tracking_available
            ? "Follow the same object from frame to frame through a video"
            : "This model cannot track this target"
        }
      >
        <input
          type="checkbox"
          checked={usage.is_tracking}
          disabled={isTrackingDisabled}
          onChange={(event) => onChange(usage.target, event.target.checked)}
        />
        Track objects
      </label>
    </>
  );
}
