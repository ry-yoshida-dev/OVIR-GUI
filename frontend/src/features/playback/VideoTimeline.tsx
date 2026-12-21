import { type ReactNode, useMemo, useRef } from "react";
import type { TimelinePayload } from "@/api/types";
import { usePointerDrag } from "@/behaviors/usePointerDrag";
import { frameAtRatio } from "@/domain/videoTime";
import { TimelineMarks, timelineHeightOf, timelineRowsOf } from "./TimelineMarks";

interface VideoTimelineProps {
  readonly timeline: TimelinePayload | null;
  readonly frameCount: number;
  readonly frame: number;
  readonly isTopClassBanded: boolean;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
}

/**
 * Timeline of a video showing what was found where, on which a click or drag seeks.
 */
export function VideoTimeline({ timeline, frameCount, frame, isTopClassBanded, onSeek }: VideoTimelineProps): ReactNode {
  const element = useRef<HTMLDivElement>(null);
  const rows = useMemo(() => timelineRowsOf(timeline), [timeline]);
  const height = timelineHeightOf(rows.length);

  const frameAt = (clientX: number): number => {
    const bounds = element.current?.getBoundingClientRect();
    if (bounds === undefined || bounds.width <= 0) return frame;
    return frameAtRatio((clientX - bounds.left) / bounds.width, frameCount);
  };

  const drag = usePointerDrag<HTMLDivElement>({
    onDrag: (event) => onSeek(frameAt(event.clientX), false),
    onDrop: (event) => onSeek(frameAt(event.clientX), true),
  });

  return (
    <div
      ref={element}
      className="timeline"
      style={{ height }}
      onPointerDown={drag.onPointerDown}
      onPointerMove={drag.onPointerMove}
      onPointerUp={drag.onPointerUp}
      onPointerCancel={drag.onPointerCancel}
      title="Click or drag to seek; marks show inferred frames and where each class was found"
    >
      <svg width="100%" height={height} viewBox={`0 0 1 ${height}`} preserveAspectRatio="none">
        <rect x={0} y={0} width={1} height={height} fill="var(--timeline-bg)" />
        {timeline !== null && (
          <TimelineMarks timeline={timeline} frameCount={frameCount} isTopClassBanded={isTopClassBanded} />
        )}
        <rect x={frame / frameCount} y={0} width={Math.max(0.002, 1 / frameCount)} height={height} fill="var(--timeline-cursor)" />
      </svg>
      {rows.length > 0 && (
        <div className="timeline-legend">
          {rows.map((entry) => (
            <span key={entry.name} style={{ color: entry.color }}>
              ■ {entry.name}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
