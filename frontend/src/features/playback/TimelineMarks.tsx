import { memo, useMemo } from "react";
import type { TimelinePayload } from "@/api/types";
import { joinedSpans, type TimelineSpan } from "@/domain/timelineSpans";

interface TimelineMarksProps {
  readonly timeline: TimelinePayload;
  readonly frameCount: number;
  readonly isTopClassBanded: boolean;
}

interface MarkProps {
  readonly span: TimelineSpan<unknown>;
  readonly frameCount: number;
  readonly y: number;
  readonly height: number;
  readonly fill: string;
  readonly opacity: number;
}

const MAX_ROWS = 8;
const ROW_HEIGHT = 7;
const TOP_ROW_HEIGHT = 10;
const BOTTOM_MARGIN = 4;
// Finest marks drawn on their own, as a share of the timeline: about a pixel on a wide screen.
const NARROWEST_MARK = 1 / 2000;
const PLAIN_MARK_COLOR = "var(--timeline-mark)";

/**
 * Classes of the timeline that were found at all, at most as many as it has rows for.
 */
export function timelineRowsOf(timeline: TimelinePayload | null): TimelinePayload["classes"] {
  return (timeline?.classes ?? []).filter((entry) => entry.values.some((value) => value > 0)).slice(0, MAX_ROWS);
}

/**
 * Height of a timeline with a row for each of the given classes.
 */
export function timelineHeightOf(rowCount: number): number {
  return TOP_ROW_HEIGHT + rowCount * ROW_HEIGHT + BOTTOM_MARGIN;
}

function Mark({ span, frameCount, y, height, fill, opacity }: MarkProps) {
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

/**
 * Inferred frames of a video and, below them, where each class was found. Kept apart from the playback cursor, which
 * moves on every played frame.
 */
export const TimelineMarks = memo(function TimelineMarks({ timeline, frameCount, isTopClassBanded }: TimelineMarksProps) {
  const marks = useMemo(() => {
    const { frames, frame_step: frameStep, classes } = timeline;
    const narrowestFrames = frameCount * NARROWEST_MARK;
    const spanAt = <Value,>(position: number, value: Value): TimelineSpan<Value> => {
      const startFrame = frames[position] ?? 0;
      return {
        startFrame,
        endFrame: Math.min(frameCount, frames[position + 1] ?? frameCount, startFrame + frameStep),
        value,
      };
    };
    const colors = new Map(classes.map((entry) => [entry.name, entry.color]));
    return {
      inferred: joinedSpans(
        frames.map((_, position) => {
          const topClass = timeline.top_classes[position] ?? null;
          return spanAt(position, topClass === null ? null : (colors.get(topClass) ?? PLAIN_MARK_COLOR));
        }),
        narrowestFrames,
        (left, right) => left ?? right,
      ),
      rows: timelineRowsOf(timeline).map((entry) => ({
        name: entry.name,
        color: entry.color,
        spans: joinedSpans(
          entry.values.flatMap((value, position) => (value > 0 ? [spanAt(position, value)] : [])),
          narrowestFrames,
          Math.max,
        ),
      })),
    };
  }, [timeline, frameCount]);
  const largest = marks.rows.reduce(
    (largestOfRows, row) => row.spans.reduce((most, span) => Math.max(most, span.value), largestOfRows),
    1,
  );
  return (
    <>
      {marks.inferred.map((span) => (
        <Mark
          key={span.startFrame}
          span={span}
          frameCount={frameCount}
          y={1}
          height={isTopClassBanded ? TOP_ROW_HEIGHT - 2 : 3}
          fill={span.value ?? PLAIN_MARK_COLOR}
          opacity={isTopClassBanded && span.value !== null ? 0.9 : 0.6}
        />
      ))}
      {marks.rows.map((row, index) =>
        row.spans.map((span) => (
          <Mark
            key={`${row.name}-${span.startFrame}`}
            span={span}
            frameCount={frameCount}
            y={TOP_ROW_HEIGHT + index * ROW_HEIGHT}
            height={ROW_HEIGHT - 1}
            fill={row.color}
            opacity={isTopClassBanded ? Math.max(0.15, span.value) : Math.max(0.35, span.value / largest)}
          />
        )),
      )}
    </>
  );
});
