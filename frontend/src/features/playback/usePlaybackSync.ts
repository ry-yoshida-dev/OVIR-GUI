import { useCallback, useEffect, useMemo, useReducer, useRef } from "react";
import { api } from "@/api/client";
import type { CurrentPicture } from "@/api/types";
import type { LiveRun } from "./LivePlaybackGate";
import { clamp } from "@/domain/numbers";
import { PlaybackPosition } from "@/domain/playbackPosition";
import {
  isInferAllLive as isInferAllLiveOf,
  isPlaybackFollowed as isPlaybackFollowedOf,
  NO_PLAYBACK_REQUESTS,
  type PlaybackRequestAction,
  playbackRequestsReducer,
  shownPicture,
} from "@/domain/playbackRequests";
import type { Call } from "@/behaviors/useActionRunner";
import { useFrameTimes } from "./useFrameTimes";
import { useKeyedInstance } from "@/behaviors/useKeyedInstance";

interface PlaybackSyncOptions {
  readonly serverCurrent: CurrentPicture | null;
  readonly frameStep: number;
  readonly isRecognitionRunning: boolean;
  readonly isAutoInferenceRunning: boolean;
  readonly call: Call;
}

export interface PlaybackSync {
  readonly current: CurrentPicture | null;
  readonly position: PlaybackPosition;
  readonly live: LiveRun | null;
  readonly isLiveRunning: boolean;
  /** Tells whether the server showed the picture. */
  readonly show: (path: string, frame: number | null) => Promise<boolean>;
  readonly seek: (frame: number, isFinal: boolean) => void;
  readonly follow: (frame: number, isStart: boolean) => void;
  readonly stepFrame: (step: number) => void;
  readonly startLive: (path: string) => void;
}

const SHOW_THROTTLE_MILLISECONDS = 150;

/**
 * Keeps the shown picture in step with the server: frames picked in the browser show at once while the server
 * catches up, seeks during playback are throttled, and playback follows inference while it runs.
 */
export function usePlaybackSync({
  serverCurrent,
  frameStep,
  isRecognitionRunning,
  isAutoInferenceRunning,
  call,
}: PlaybackSyncOptions): PlaybackSync {
  const [requests, dispatch] = useReducer(playbackRequestsReducer, NO_PLAYBACK_REQUESTS);
  const showTimer = useRef<number | undefined>(undefined);
  const lastShowAt = useRef(0);
  const isAutoInferenceRunningRef = useRef(isAutoInferenceRunning);

  useEffect(() => {
    isAutoInferenceRunningRef.current = isAutoInferenceRunning;
  }, [isAutoInferenceRunning]);

  useEffect(() => () => window.clearTimeout(showTimer.current), []);

  // Requests the server's report settles are dropped during render, so that no render shows them.
  const observation: PlaybackRequestAction = { type: "observed", current: serverCurrent, isRecognitionRunning };
  const checked = playbackRequestsReducer(requests, observation);
  if (checked !== requests) dispatch(observation);

  const frameTimes = useFrameTimes(serverCurrent);
  const current = useMemo(
    () => shownPicture(serverCurrent, checked.pendingFrame, frameStep, frameTimes),
    [serverCurrent, checked.pendingFrame, frameStep, frameTimes],
  );
  const currentPath = current?.path ?? null;
  const position = useKeyedInstance(
    currentPath,
    () => new PlaybackPosition(),
  );

  const isInferAllLive = isInferAllLiveOf(checked, isRecognitionRunning);
  const isPlaybackFollowed = isPlaybackFollowedOf(checked, isAutoInferenceRunning);
  const liveRequest = checked.live;
  const followRequest = checked.follow;
  const live = useMemo(() => {
    if (liveRequest !== null)
      return {
        serial: liveRequest.serial,
        isRunning: isInferAllLive,
        frameStep,
      };
    if (followRequest !== null)
      return {
        serial: followRequest.serial,
        isRunning: isPlaybackFollowed,
        frameStep,
      };
    return null;
  }, [liveRequest, followRequest, isInferAllLive, isPlaybackFollowed, frameStep]);

  const show = useCallback(
    async (path: string, frame: number | null): Promise<boolean> => {
      window.clearTimeout(showTimer.current);
      dispatch({ type: "shown", path, frame });
      lastShowAt.current = Date.now();
      const isShown = await call(() => api.show(path, frame));
      if (!isShown) dispatch({ type: "failed", path, frame });
      return isShown;
    },
    [call],
  );

  const showThrottled = useCallback(
    (path: string, frame: number, isPlaying: boolean, isFinal: boolean) => {
      window.clearTimeout(showTimer.current);
      const send = () => {
        lastShowAt.current = Date.now();
        void call(async () => {
          const reply = await api.show(path, frame, isPlaying, !isFinal);
          if (!isPlaying) return;
          dispatch({ type: "followReplied", path, isFollowed: reply.is_following_playback });
        }).then((isShown) => {
          if (!isShown) dispatch({ type: "failed", path, frame });
        });
      };
      const elapsed = Date.now() - lastShowAt.current;
      if (isFinal || elapsed >= SHOW_THROTTLE_MILLISECONDS) send();
      else
        showTimer.current = window.setTimeout(
          send,
          SHOW_THROTTLE_MILLISECONDS - elapsed,
        );
    },
    [call],
  );

  const seek = useCallback(
    (frame: number, isFinal: boolean) => {
      if (currentPath === null) return;
      dispatch({ type: "sought", path: currentPath, frame });
      showThrottled(currentPath, frame, false, isFinal);
    },
    [currentPath, showThrottled],
  );

  const follow = useCallback(
    (frame: number, isStart: boolean) => {
      if (currentPath === null) return;
      dispatch({
        type: "followed",
        path: currentPath,
        frame,
        isAutoInferenceRunning: isAutoInferenceRunningRef.current,
      });
      showThrottled(currentPath, frame, true, isStart);
    },
    [currentPath, showThrottled],
  );

  const stepFrame = useCallback(
    (step: number) => {
      if (
        current === null ||
        current.frame === null ||
        current.frame_count === null
      )
        return;
      seek(clamp(current.frame + step, 0, current.frame_count - 1), true);
    },
    [current, seek],
  );

  const startLive = useCallback((path: string) => {
    dispatch({ type: "liveStarted", path });
  }, []);

  return {
    current,
    position,
    live,
    isLiveRunning: isInferAllLive || isPlaybackFollowed,
    show,
    seek,
    follow,
    stepFrame,
    startLive,
  };
}
