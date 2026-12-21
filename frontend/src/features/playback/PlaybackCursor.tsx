import type { ReactNode } from "react";
import { type Playhead, usePlayedFrame } from "./usePlayedFrame";

interface PlaybackCursorProps {
  readonly playhead: Playhead;
  readonly frameCount: number;
}

/**
 * Line over the count chart at the frame in view.
 */
export function PlaybackCursor({ playhead, frameCount }: PlaybackCursorProps): ReactNode {
  const frame = usePlayedFrame(playhead);
  return (
    <div className="track-cursor-layer">
      <div className="track-cursor" style={{ left: `${(frame / frameCount) * 100}%` }} />
    </div>
  );
}
