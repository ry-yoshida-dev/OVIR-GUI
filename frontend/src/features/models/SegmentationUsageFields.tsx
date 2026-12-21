import type { ReactNode } from "react";
import type { SegmentationTargetValue, SegmentationUsage } from "@/api/types";
import { TargetPicker } from "./TargetPicker";
import { TrackingPicker } from "./TrackingPicker";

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
export function SegmentationUsageFields({ usage, isDisabled, onChange }: SegmentationUsageFieldsProps): ReactNode {
  return (
    <>
      <span>Target</span>
      <TargetPicker usage={usage} isDisabled={isDisabled} onChoose={(target) => onChange(target, null)} />
      <span>Video</span>
      <TrackingPicker usage={usage} isDisabled={isDisabled} onChoose={(isTracking) => onChange(usage.target, isTracking)} />
    </>
  );
}
