import type { ReactNode } from "react";
import type { TimelineSpan } from "@/domain/timelineSpans";

// Finest marks drawn on their own, as a share of the timeline: about a pixel on a wide screen.
export const NARROWEST_MARK = 1 / 2000;

interface TimelineMarkProps {
  readonly span: TimelineSpan<unknown>;
  readonly frameCount: number;
  readonly y: number;
  readonly height: number;
  readonly fill: string;
  readonly opacity: number;
}

/**
 * One span of frames on the timeline, drawn at least as wide as the finest mark.
 */
export function TimelineMark({ span, frameCount, y, height, fill, opacity }: TimelineMarkProps): ReactNode {
  return (
    <rect
      x={span.startFrame / frameCount}
      y={y}
      width={Math.max(NARROWEST_MARK, (span.endFrame - span.startFrame) / frameCount)}
      height={height}
      fill={fill}
      opacity={opacity}
    />
  );
}
