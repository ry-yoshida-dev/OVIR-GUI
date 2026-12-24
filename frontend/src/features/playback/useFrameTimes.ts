import { useMemo } from "react";
import { api } from "@/api/client";
import { useAsyncResource } from "@/behaviors/useAsyncResource";
import { FrameTimes } from "@/domain/frameTimes";

/** What the server tells of a video wherever it lists it. */
interface TimedVideo {
  readonly path: string;
  readonly version: string | null;
  readonly frame_count: number | null;
  readonly fps: number | null;
  readonly is_frame_rate_constant: boolean;
}

const FALLBACK_FRAMES_PER_SECOND = 30;

/**
 * Times of the frames of a video. Those of a varying frame rate are loaded; until then they count as evenly spaced.
 */
export function useFrameTimes(video: TimedVideo | null): FrameTimes {
  const path = video?.path ?? "";
  const version = video?.version ?? null;
  const loaded = useAsyncResource(
    video === null || video.is_frame_rate_constant ? null : JSON.stringify([path, version]),
    () => api.frameTimes(path, version),
    { isStaleShown: false },
  );
  const frameCount = Math.max(1, video?.frame_count ?? 1);
  const framesPerSecond = video?.fps ?? FALLBACK_FRAMES_PER_SECOND;
  return useMemo(
    () => new FrameTimes(frameCount, framesPerSecond, loaded?.seconds.length === frameCount ? loaded.seconds : null),
    [frameCount, framesPerSecond, loaded],
  );
}
