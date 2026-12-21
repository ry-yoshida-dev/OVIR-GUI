import type { ReactNode } from "react";
import type { SegmentationTargetValue, SegmentationUsage } from "@/api/types";
import { PicturePicker } from "@/components/PicturePicker";
import { CarMask } from "@/features/canvas/car-pictures/CarMask";
import { Picture } from "@/features/canvas/car-pictures/Picture";
import { Tag } from "@/features/canvas/car-pictures/Tag";
import { TwoCars } from "./TwoCars";

interface TargetPickerProps {
  readonly usage: SegmentationUsage;
  readonly isDisabled: boolean;
  readonly onChoose: (target: SegmentationTargetValue) => void;
}

const USES_PROMPTS: Record<SegmentationTargetValue, boolean> = {
  all_matches: true,
  single_match: true,
  everything: false,
};

/** What each target segments, on two cars whose class prompt is "car". */
const TARGET_PICTURES: Record<SegmentationTargetValue, ReactNode> = {
  all_matches: (
    <Picture>
      <TwoCars masks={[<CarMask key="left" />, <CarMask key="right" />]} />
      <Tag text="car" x={3} />
      <Tag text="car" x={38} />
    </Picture>
  ),
  single_match: (
    <Picture>
      <TwoCars masks={[<CarMask key="left" />, null]} />
      <Tag text="left car" x={3} />
    </Picture>
  ),
  everything: (
    <Picture>
      <rect className="car-picture-region sky" width={64} height={22} />
      <rect className="car-picture-region ground" y={22} width={64} height={18} />
      <TwoCars masks={[<CarMask key="left" tone="second" />, <CarMask key="right" tone="third" />]} />
    </Picture>
  ),
};

/**
 * Field choosing what a segmentation model segments, opening a table that pictures each target and marks which use
 * the class prompts. Targets the model cannot run stay listed but disabled.
 */
export function TargetPicker({ usage, isDisabled, onChoose }: TargetPickerProps): ReactNode {
  return (
    <PicturePicker
      label="Target"
      description="Which objects get a mask: those matching the prompts, or every object in the picture."
      chosen={usage.target}
      options={usage.targets.map((entry) => ({
        value: entry.value,
        title: entry.title,
        picture: TARGET_PICTURES[entry.value],
        isAvailable: entry.is_available,
        cells: [
          <span
            key="prompts"
            className="picture-menu-mark"
            aria-label={USES_PROMPTS[entry.value] ? "Uses the prompts" : "Does not use the prompts"}
          >
            {USES_PROMPTS[entry.value] ? "✓" : "–"}
          </span>,
        ],
      }))}
      columns={["Prompts"]}
      isDisabled={isDisabled}
      title="What is segmented; choices this model cannot run are disabled"
      unavailableTitle="This model cannot segment this target"
      onChoose={onChoose}
    />
  );
}
