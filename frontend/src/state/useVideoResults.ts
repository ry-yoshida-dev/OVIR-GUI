import { api } from "@/api/client";
import type { VideoFramesPayload } from "@/api/types";
import { FrameResultIndex } from "@/domain/frameResultIndex";
import type { PlaybackPosition } from "@/domain/playbackPosition";
import { useAccumulatedResource } from "@/behaviors/useAsyncResource";

export interface VideoResults {
  readonly path: string;
  readonly index: FrameResultIndex;
  /** Revision of the frames held; null while they mix several. */
  readonly revision: string | null;
}

interface LoadedFrames {
  readonly payload: VideoFramesPayload;
  readonly isIncremental: boolean;
}

interface VideoResultsOptions {
  readonly videoPath: string | null;
  readonly currentPath: string | null;
  readonly revision: string | null;
  readonly isLiveRunning: boolean;
  readonly frameStep: number;
  readonly position: PlaybackPosition;
  readonly onError: (error: unknown) => void;
}

const VIDEO_RESULTS_DEBOUNCE_MILLISECONDS = 200;
const LIVE_RESULTS_DEBOUNCE_MILLISECONDS = 30;
const LIVE_FETCH_SAMPLES = 120;
const RETRY_MILLISECONDS = 2000;

/**
 * Loads the results of every inferred frame of a video, then only the frames that changed whenever the revision of its
 * results does; while a live run plays it, only the frames just ahead of playback are loaded and merged into those known.
 */
export function useVideoResults({
  videoPath,
  currentPath,
  revision,
  isLiveRunning,
  frameStep,
  position,
  onError,
}: VideoResultsOptions): VideoResults | null {
  const isFollowingLive = isLiveRunning && videoPath === currentPath;
  const isIncrementalFrom = (known: VideoResults | null): known is VideoResults =>
    isFollowingLive &&
    known !== null &&
    known.path === videoPath;

  return useAccumulatedResource<LoadedFrames, VideoResults>(
    videoPath === null
      ? null
      : JSON.stringify([videoPath, revision, isFollowingLive ? frameStep : null]),
    async (known) => {
      const path = videoPath ?? "";
      const heldRevision = known?.path === path ? known.revision : null;
      if (!isIncrementalFrom(known))
        return {
          payload: await api.videoFrames(path, heldRevision),
          isIncremental: false,
        };
      const shownFrame = position.current() ?? 0;
      const afterFrame =
        known.index.coveredUntil(shownFrame, frameStep) ?? shownFrame - 1;
      const payload = await api.videoFramesBetween(path, afterFrame, afterFrame + frameStep * LIVE_FETCH_SAMPLES);
      return { payload, isIncremental: true };
    },
    {
      onError,
      queue: videoPath,
      retryMilliseconds: RETRY_MILLISECONDS,
      debounceMilliseconds: (known) =>
        isIncrementalFrom(known)
          ? LIVE_RESULTS_DEBOUNCE_MILLISECONDS
          : VIDEO_RESULTS_DEBOUNCE_MILLISECONDS,
      accumulate: ({ payload, isIncremental }, previous) => {
        const isMerged = isIncremental || payload.since !== null;
        return {
          path: payload.path,
          index:
            isMerged && previous !== null && previous.path === payload.path
              ? previous.index.merged(payload)
              : new FrameResultIndex(payload),
          revision: isIncremental ? null : payload.revision,
        };
      },
    },
  );
}
