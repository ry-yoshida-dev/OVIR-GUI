import { memo, type ReactNode } from "react";
import { onPressKeys } from "@/behaviors/pressKeys";
import type { FrameTimes } from "@/domain/frameTimes";
import type { VideoEvent } from "@/domain/videoEvents";
import { formatSeconds } from "@/domain/videoTime";

interface VideoEventRowProps {
  readonly event: VideoEvent;
  readonly height: number;
  readonly frameTimes: FrameTimes;
  readonly color: string;
  readonly isActive: boolean;
  readonly onHoverClass: (className: string | null) => void;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
}

/**
 * One event of a video; pressing it seeks to its start, and pressing its peak to its most confident frame.
 */
export const VideoEventRow = memo(function VideoEventRow({
  event,
  height,
  frameTimes,
  color,
  isActive,
  onHoverClass,
  onSeek,
}: VideoEventRowProps): ReactNode {
  const startSeconds = frameTimes.secondsOf(event.startFrame);
  const endSeconds = frameTimes.secondsOf(event.shownEndFrame);
  const seekToStart = () => onSeek(event.startFrame, true);
  const seekToPeak = () => onSeek(event.peakFrame, true);
  return (
    <tr
      className={isActive ? "current" : ""}
      style={{ height }}
      tabIndex={0}
      onClick={seekToStart}
      onKeyDown={onPressKeys(seekToStart)}
      onMouseEnter={() => onHoverClass(event.className)}
      onMouseLeave={() => onHoverClass(null)}
      title={`Frames #${event.startFrame}–#${event.endFrame} on ${event.sampleCount} sampled frames`}
    >
      <td>
        <span className="swatch event-swatch" style={{ background: color }} />
        {event.className}
      </td>
      <td className="mono">{formatSeconds(startSeconds)}</td>
      <td className="mono">{formatSeconds(endSeconds)}</td>
      <td className="mono number">{(endSeconds - startSeconds).toFixed(1)}s</td>
      <td
        className="mono number link"
        tabIndex={0}
        onClick={(clickEvent) => {
          clickEvent.stopPropagation();
          seekToPeak();
        }}
        onKeyDown={onPressKeys(seekToPeak)}
      >
        {event.peakConfidence.toFixed(2)}
      </td>
      <td className="mono number">{event.maximumCount}</td>
    </tr>
  );
});
