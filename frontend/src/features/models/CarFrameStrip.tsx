import type { ReactNode } from "react";
import { Car } from "@/features/canvas/car-pictures/Car";
import { CarMask } from "@/features/canvas/car-pictures/CarMask";
import { Picture } from "@/features/canvas/car-pictures/Picture";
import { Placed } from "@/features/canvas/car-pictures/Placed";
import { Tag } from "@/features/canvas/car-pictures/Tag";

interface CarFrameStripProps {
  /** Tag of the car on each frame, such as its number. */
  readonly tags: readonly string[];
}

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

/**
 * Three frames of a video with a car driving right, each frame tagged with the car's number, above an arrow of time.
 */
export function CarFrameStrip({ tags }: CarFrameStripProps): ReactNode {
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
