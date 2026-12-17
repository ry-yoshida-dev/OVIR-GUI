import type { SegmentationUsage } from "@/api/types";
import { PicturePicker } from "@/components/PicturePicker";
import { Car, CarMask, Picture, Placed, Tag } from "@/features/canvas/CarPictures";

interface TrackingPickerProps {
  readonly usage: SegmentationUsage;
  readonly isDisabled: boolean;
  readonly onChoose: (isTracking: boolean) => void;
}

type VideoMode = "separately" | "tracking";

const FRAME_COUNT = 3;
const FRAME_WIDTH = 46;
const FRAME_HEIGHT = 44;
const FRAME_GAP = 4;
const CAR_SCALE = 0.62;
const CAR_TOP = 13;
const CAR_MARGIN = 4;
/** Left edge of the car body, which spans 13 to 51 before scaling, so that it drives evenly from the left of the first
 * frame through the middle to the right of the last. */
const BODY_LEFT = 13 * CAR_SCALE;
const BODY_WIDTH = 38 * CAR_SCALE;
const CAR_STEP = (FRAME_WIDTH - BODY_WIDTH - 2 * CAR_MARGIN) / (FRAME_COUNT - 1);
const ARROW_Y = 50;
const ARROW_HEAD = 6;
const STRIP_WIDTH = FRAME_COUNT * FRAME_WIDTH + (FRAME_COUNT - 1) * FRAME_GAP;
const FRAMES = Array.from({ length: FRAME_COUNT }, (_, index) => index);

/** Three frames of a video with a car driving right, each frame tagged with the car's number, above an arrow of time. */
function FrameStrip({ tags }: { readonly tags: readonly string[] }) {
  return (
    <Picture width={STRIP_WIDTH} height={ARROW_Y + 4} isBare>
      {FRAMES.map((index) => {
        const frameX = index * (FRAME_WIDTH + FRAME_GAP);
        return (
          <g key={index}>
            <rect className="car-picture-frame" x={frameX + 0.5} y={0.5} width={FRAME_WIDTH - 1} height={FRAME_HEIGHT - 1} />
            <Placed x={frameX + CAR_MARGIN + index * CAR_STEP - BODY_LEFT} y={CAR_TOP} scale={CAR_SCALE}>
              <Car />
              <CarMask />
            </Placed>
            <Tag text={tags[index] ?? ""} x={frameX + 2} />
          </g>
        );
      })}
      <line className="car-picture-time" x1={2} y1={ARROW_Y} x2={STRIP_WIDTH - ARROW_HEAD} y2={ARROW_Y} />
      <path className="car-picture-time-head" d={`M${STRIP_WIDTH} ${ARROW_Y} l-${ARROW_HEAD} -3.5 v7 Z`} />
    </Picture>
  );
}

/**
 * Field choosing whether a segmentation model finds objects in each video frame on its own or follows each object
 * through the frames, pictured by the number the same car gets frame after frame.
 */
export function TrackingPicker({ usage, isDisabled, onChoose }: TrackingPickerProps) {
  return (
    <PicturePicker<VideoMode>
      label="Video"
      description="Whether an object found in one frame keeps its number in the next frames."
      chosen={usage.is_tracking ? "tracking" : "separately"}
      options={[
        {
          value: "separately",
          title: "Each frame separately",
          picture: <FrameStrip tags={["car 1", "car 2", "car 3"]} />,
          isAvailable: true,
        },
        {
          value: "tracking",
          title: "Track objects",
          picture: <FrameStrip tags={["car 1", "car 1", "car 1"]} />,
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
