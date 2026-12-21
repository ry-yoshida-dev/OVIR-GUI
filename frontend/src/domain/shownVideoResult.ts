import type { FramePayload } from "@/api/types";
import type { FrameResultIndex } from "@/domain/frameResultIndex";

/**
 * Result drawn on a video frame: the result of that frame, or one interpolated from the samples around it when asked
 * for, else the frame result the server sent if it was inferred on exactly that frame.
 */
export function shownVideoResultOf(
  results: FrameResultIndex | null,
  frame: FramePayload | null,
  timeId: number,
  isInterpolated: boolean,
): FramePayload | null {
  const indexed = results === null ? null : isInterpolated ? results.interpolatedAt(timeId) : results.resultAt(timeId);
  return indexed ?? (frame !== null && frame.frame === timeId && frame.is_exact ? frame : null);
}
