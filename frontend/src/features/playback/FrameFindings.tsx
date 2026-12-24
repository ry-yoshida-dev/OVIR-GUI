import { type ReactNode, useMemo } from "react";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import type { FrameTimes } from "@/domain/frameTimes";
import { type ClassColors, classColorOf } from "@/domain/frameView";
import { formatSeconds } from "@/domain/videoTime";
import { type Playhead, usePlayedFrame } from "./usePlayedFrame";

interface FrameFindingsProps {
  readonly playhead: Playhead;
  readonly results: FrameResultIndex;
  readonly frameTimes: FrameTimes;
  readonly classColors: ClassColors;
}

/**
 * Position in the video and how many findings of each class are kept on the frame in view.
 */
export function FrameFindings({ playhead, results, frameTimes, classColors }: FrameFindingsProps): ReactNode {
  const frame = usePlayedFrame(playhead);
  const counts = useMemo(() => {
    const found = new Map<string, number>();
    const shown = results.resultAt(frame);
    if (shown === null || !shown.is_recognized) return found;
    for (const finding of shown.findings) {
      if (finding.is_accepted && finding.is_passing) found.set(finding.class_name, (found.get(finding.class_name) ?? 0) + 1);
    }
    return found;
  }, [results, frame]);
  return (
    <>
      <span className="mono small">
        {formatSeconds(frameTimes.secondsOf(frame))} · #{frame}
      </span>
      {counts.size === 0 ? (
        <span className="muted small">nothing here</span>
      ) : (
        [...counts].map(([className, count]) => (
          <span key={className} className="now-chip">
            <span className="swatch" style={{ background: classColorOf(classColors, className) }} />
            {className}
            {count > 1 && <b>×{count}</b>}
          </span>
        ))
      )}
    </>
  );
}
