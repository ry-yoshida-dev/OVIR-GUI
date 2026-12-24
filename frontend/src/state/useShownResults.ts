import { useDeferredValue, useMemo, useState } from "react";
import { errorMessage } from "@/api/client";
import { reportError } from "@/behaviors/errorReports";
import type {
  CurrentPicture,
  FramePayload,
  MediaEntry,
  ResultsPayload,
  TimelinePayload,
  WorkspaceState,
} from "@/api/types";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import type { PlaybackPosition } from "@/domain/playbackPosition";
import { pictureKeyOf } from "@/domain/resultTable";
import type { ReviewFilter } from "@/domain/reviewFilter";
import { useFramePayload } from "./useFramePayload";
import { useTimeline } from "./useTimeline";
import { useVideoResults } from "./useVideoResults";

interface ShownResultsOptions {
  readonly state: WorkspaceState | null;
  readonly results: ResultsPayload | null;
  readonly resultsVersion: number;
  readonly current: CurrentPicture | null;
  readonly isLiveRunning: boolean;
  readonly position: PlaybackPosition;
  readonly draftFilter: ReviewFilter | null;
}

export interface ShownResults {
  readonly markedResults: ResultsPayload | null;
  readonly markedFramePayload: FramePayload | null;
  readonly resultPictureKey: string | null;
  readonly timeline: TimelinePayload | null;
  readonly chartedVideo: MediaEntry | null;
  readonly chartedVideoResults: FrameResultIndex | null;
  readonly isChartedVideoCurrent: boolean;
}

/**
 * Loads the results shown for the current picture and for the charted video, the current one or else the last
 * video shown, marked with the review thresholds being dragged.
 */
export function useShownResults({
  state,
  results,
  resultsVersion,
  current,
  isLiveRunning,
  position,
  draftFilter,
}: ShownResultsOptions): ShownResults {
  const [lastVideoPath, setLastVideoPath] = useState<string | null>(null);
  // Marking every picture takes long with many results, so the table, the gallery and the statistics follow a dragged
  // threshold when the browser has time, while the shown picture and video follow it at once.
  const deferredFilter = useDeferredValue(draftFilter);
  const currentPath = current?.path ?? null;
  const isVideo = current?.kind === "video";
  if (isVideo && currentPath !== null && lastVideoPath !== currentPath)
    setLastVideoPath(currentPath);

  // Nothing the user pressed asked for these loads, so their failures go to the notices.
  const reportFailure = (subject: string) => (error: unknown) =>
    reportError(`Cannot load ${subject}: ${errorMessage(error)}`, null);
  const frameRefreshToken = `${state?.shown_profile_key}:${state?.compared_profile_key}:${JSON.stringify(state?.thresholds)}:${resultsVersion}:${state?.status.serial}`;
  const framePayload = useFramePayload(
    currentPath,
    current?.frame ?? null,
    frameRefreshToken,
    reportFailure("the result of the shown picture"),
  );
  const chartedVideo: MediaEntry | null = useMemo(() => {
    const videos = state?.media.filter((entry) => entry.kind === "video") ?? [];
    const preferredPath = isVideo ? currentPath : lastVideoPath;
    return (
      videos.find((entry) => entry.path === preferredPath) ?? videos[0] ?? null
    );
  }, [state?.media, isVideo, currentPath, lastVideoPath]);
  const timeline = useTimeline(
    isVideo ? currentPath : null,
    // The lines of the classes carry their names and colors.
    JSON.stringify([
      isVideo ? chartedVideo?.results_revision : null,
      state?.sampling.frame_step,
      state?.classes.map((entry) => [entry.name, entry.color]),
    ]),
    reportFailure("the timeline of the video"),
  );

  const chartedVideoPath = chartedVideo?.path ?? null;
  const videoResults = useVideoResults({
    videoPath: chartedVideoPath,
    currentPath,
    revision: chartedVideo?.results_revision ?? null,
    isLiveRunning,
    frameStep: state?.sampling.frame_step ?? 1,
    position,
    onError: reportFailure("the results of the video"),
  });
  const chartedVideoResults = useMemo(() => {
    if (videoResults === null || videoResults.path !== chartedVideoPath)
      return null;
    return draftFilter === null
      ? videoResults.index
      : draftFilter.markedVideo(videoResults.index);
  }, [videoResults, chartedVideoPath, draftFilter]);

  const markedResults = useMemo(
    () =>
      deferredFilter === null || results === null
        ? results
        : deferredFilter.markedResults(results),
    [deferredFilter, results],
  );
  const markedFramePayload = useMemo(
    () =>
      draftFilter === null || framePayload === null
        ? framePayload
        : draftFilter.markedFrame(framePayload),
    [draftFilter, framePayload],
  );

  return {
    markedResults,
    markedFramePayload,
    resultPictureKey:
      framePayload === null || framePayload.path !== currentPath
        ? null
        : pictureKeyOf(framePayload.path, framePayload.result_frame),
    timeline,
    chartedVideo,
    chartedVideoResults,
    isChartedVideoCurrent:
      chartedVideoPath !== null && chartedVideoPath === currentPath,
  };
}
