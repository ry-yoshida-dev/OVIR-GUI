import type { ReactNode } from "react";
import type { SegmentationUsage } from "@/api/types";
import { PicturePicker } from "@/components/PicturePicker";
import { CarFrameStrip } from "./CarFrameStrip";

interface TrackingPickerProps {
  readonly usage: SegmentationUsage;
  readonly isDisabled: boolean;
  readonly onChoose: (isTracking: boolean) => void;
}

type VideoMode = "separately" | "tracking";
/**
 * Field choosing whether a segmentation model finds objects in each video frame on its own or follows each object
 * through the frames, pictured by the number the same car gets frame after frame.
 */
export function TrackingPicker({ usage, isDisabled, onChoose }: TrackingPickerProps): ReactNode {
  return (
    <PicturePicker<VideoMode>
      label="Video"
      description="Whether an object found in one frame keeps its number in the next frames."
      chosen={usage.is_tracking ? "tracking" : "separately"}
      options={[
        {
          value: "separately",
          title: "Each frame separately",
          picture: <CarFrameStrip tags={["car 1", "car 2", "car 3"]} />,
          isAvailable: true,
        },
        {
          value: "tracking",
          title: "Track objects",
          picture: <CarFrameStrip tags={["car 1", "car 1", "car 1"]} />,
          isAvailable: usage.is_tracking_available,
        },
      ]}
      isDisabled={isDisabled}
      title="How objects are found in videos; choices this model cannot run are disabled"
      unavailableTitle="This model cannot track this target"
      onChoose={(mode) => onChoose(mode === "tracking")}
    />
  );
}
