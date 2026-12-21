import type { ReactElement } from "react";
import { ESTIMATED_OPACITY } from "./carShape";
import { Picture } from "./Picture";

const FRAME_XS: readonly number[] = [10, 26, 42, 58, 74, 90, 106];
const FRAME_LINE_Y = 32;
const FRAME_BOX_SIZE = { width: 10, height: 9 } as const;

interface FrameTimelineProps {
  readonly isEstimated: boolean;
}

/** Strip of video frames with a box on every other frame, and on the frames between when boxes are estimated. */
export function FrameTimeline({ isEstimated }: FrameTimelineProps): ReactElement {
  return (
    <Picture width={116}>
      <line className="car-picture-timeline" x1={4} y1={FRAME_LINE_Y} x2={112} y2={FRAME_LINE_Y} />
      {FRAME_XS.map((x) => (
        <line key={`tick-${x}`} className="car-picture-tick" x1={x} y1={FRAME_LINE_Y - 2.5} x2={x} y2={FRAME_LINE_Y + 2.5} />
      ))}
      {FRAME_XS.map((x, index) => {
        const isInferred = index % 2 === 0;
        if (!isInferred && !isEstimated) return null;
        return (
          <rect
            key={`box-${x}`}
            className="car-picture-frame-box"
            x={x - FRAME_BOX_SIZE.width / 2}
            y={17 - index * 1.5}
            {...FRAME_BOX_SIZE}
            opacity={isInferred ? 1 : ESTIMATED_OPACITY}
          />
        );
      })}
    </Picture>
  );
}
