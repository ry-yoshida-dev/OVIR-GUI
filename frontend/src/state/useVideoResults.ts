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
  /** Results the frames add to; null when the payload holds every frame. */
  readonly base: FrameResultIndex | null;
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
      const held = known?.path === path ? known : null;
      if (!isIncrementalFrom(known)) {
        const payload = await api.videoFrames(path, held?.revision ?? null);
        return {
          payload,
          base: payload.since === null ? null : (held?.index ?? null),
          isIncremental: false,
        };
      }
      const shownFrame = position.current() ?? 0;
      const afterFrame =
        known.index.coveredUntil(shownFrame, frameStep) ?? shownFrame - 1;
      const payload = await api.videoFramesBetween(path, afterFrame, afterFrame + frameStep * LIVE_FETCH_SAMPLES);
      return { payload, base: known.index, isIncremental: true };
    },
    {
      onError,
      queue: videoPath,
      retryMilliseconds: RETRY_MILLISECONDS,
      debounceMilliseconds: (known) =>
        isIncrementalFrom(known)
          ? LIVE_RESULTS_DEBOUNCE_MILLISECONDS
          : VIDEO_RESULTS_DEBOUNCE_MILLISECONDS,
      // Added to the results the request followed, as those of another video may have arrived since.
      accumulate: ({ payload, base, isIncremental }) => ({
        path: payload.path,
        index: base === null ? new FrameResultIndex(payload) : base.merged(payload),
        revision: isIncremental ? null : payload.revision,
      }),
    },
  );
}
