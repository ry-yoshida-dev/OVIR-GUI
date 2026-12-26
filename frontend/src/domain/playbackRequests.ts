import type { CurrentPicture } from "@/api/types";
import type { FrameTimes } from "@/domain/frameTimes";
import { formatSeconds } from "@/domain/videoTime";

/** A frame picked in the browser that the server has not shown yet. */
export interface FrameRequest {
  readonly path: string;
  readonly frame: number;
}

/** Playback following an inference over the whole video, until the server has been seen busy and idle again. */
export interface LiveRequest {
  readonly path: string;
  readonly serial: number;
  readonly isBusySeen: boolean;
}

/** Playback that automatic inference follows while the server says it keeps up. */
export interface FollowRequest {
  readonly path: string;
  readonly serial: number;
  readonly isFollowed: boolean;
}

export interface PlaybackRequests {
  readonly pendingFrame: FrameRequest | null;
  readonly live: LiveRequest | null;
  readonly follow: FollowRequest | null;
  /** Serial of the last live or followed run, so that each run is told apart from the one before. */
  readonly serial: number;
}

/** What the server reported last, against which the requests are checked. */
export interface PlaybackObservation {
  readonly current: { readonly path: string; readonly frame: number | null } | null;
  readonly isRecognitionRunning: boolean;
}

export type PlaybackRequestAction =
  | { readonly type: "shown"; readonly path: string; readonly frame: number | null }
  | { readonly type: "sought"; readonly path: string; readonly frame: number }
  | {
      readonly type: "followed";
      readonly path: string;
      readonly frame: number;
      readonly isAutoInferenceRunning: boolean;
    }
  /** The server could not show a frame, which must not stay on screen while the server is on another one. */
  | { readonly type: "failed"; readonly path: string; readonly frame: number | null }
  | { readonly type: "followReplied"; readonly path: string; readonly isFollowed: boolean }
  | { readonly type: "liveStarted"; readonly path: string }
  | ({ readonly type: "observed" } & PlaybackObservation);

export const NO_PLAYBACK_REQUESTS: PlaybackRequests = {
  pendingFrame: null,
  live: null,
  follow: null,
  serial: 0,
};

const TIMESTAMP_FRACTION_DIGITS = 3;

function observedLive(live: LiveRequest | null, path: string | null, isRecognitionRunning: boolean): LiveRequest | null {
  if (live === null) return null;
  if (live.path !== path) return null;
  if (isRecognitionRunning && !live.isBusySeen) return { ...live, isBusySeen: true };
  if (!isRecognitionRunning && live.isBusySeen) return null;
  return live;
}

/**
 * Drops the requests that the server's report settles: a pending frame once the server shows it or another file, and
 * live or followed runs of a file no longer shown or of an inference that has ended. Returns the same object when
 * nothing changes, so that checking during every render costs no update.
 */
function observed(requests: PlaybackRequests, observation: PlaybackObservation): PlaybackRequests {
  const { current } = observation;
  const path = current?.path ?? null;
  const { pendingFrame } = requests;
  const nextPendingFrame =
    pendingFrame !== null && current !== null && (current.path !== pendingFrame.path || current.frame === pendingFrame.frame)
      ? null
      : pendingFrame;
  const nextLive = observedLive(requests.live, path, observation.isRecognitionRunning);
  const nextFollow = requests.follow !== null && requests.follow.path !== path ? null : requests.follow;
  if (nextPendingFrame === pendingFrame && nextLive === requests.live && nextFollow === requests.follow) return requests;
  return { ...requests, pendingFrame: nextPendingFrame, live: nextLive, follow: nextFollow };
}

/** Requests after a picture was asked for, a seek, a reply of the server, a started run or a new report. */
export function playbackRequestsReducer(requests: PlaybackRequests, action: PlaybackRequestAction): PlaybackRequests {
  switch (action.type) {
    case "shown":
      return action.frame === null ? requests : { ...requests, pendingFrame: { path: action.path, frame: action.frame } };
    case "sought":
      return { ...requests, pendingFrame: { path: action.path, frame: action.frame }, follow: null };
    case "followed": {
      const serial = requests.serial + 1;
      const { follow } = requests;
      return {
        ...requests,
        serial,
        pendingFrame: { path: action.path, frame: action.frame },
        follow:
          follow !== null && follow.path === action.path
            ? follow
            : { path: action.path, serial, isFollowed: action.isAutoInferenceRunning },
      };
    }
    case "failed": {
      const { pendingFrame } = requests;
      const isPending = pendingFrame?.path === action.path && pendingFrame.frame === action.frame;
      return isPending ? { ...requests, pendingFrame: null } : requests;
    }
    case "followReplied": {
      const { follow } = requests;
      if (follow === null || follow.path !== action.path) return requests;
      return { ...requests, follow: { ...follow, isFollowed: action.isFollowed } };
    }
    case "liveStarted": {
      const serial = requests.serial + 1;
      return { ...requests, serial, live: { path: action.path, serial, isBusySeen: false } };
    }
    case "observed":
      return observed(requests, action);
    default: {
      const unexpected: never = action;
      throw new TypeError(`Unexpected playback request action: ${JSON.stringify(unexpected)}`);
    }
  }
}

/** Whether playback follows an inference over the whole video; the requests must have been checked against the server. */
export function isInferAllLive(requests: PlaybackRequests, isRecognitionRunning: boolean): boolean {
  return requests.live !== null && (isRecognitionRunning || !requests.live.isBusySeen);
}

/** Whether automatic inference follows playback; the requests must have been checked against the server. */
export function isPlaybackFollowed(requests: PlaybackRequests, isAutoInferenceRunning: boolean): boolean {
  return requests.follow !== null && requests.follow.isFollowed && isAutoInferenceRunning;
}

/** The picture the server shows, at the frame picked in the browser while the server catches up. */
export function shownPicture(
  serverCurrent: CurrentPicture | null,
  pendingFrame: FrameRequest | null,
  frameStep: number,
  frameTimes: FrameTimes,
): CurrentPicture | null {
  if (serverCurrent === null) return null;
  if (pendingFrame === null || pendingFrame.path !== serverCurrent.path || serverCurrent.kind !== "video")
    return serverCurrent;
  return {
    ...serverCurrent,
    frame: pendingFrame.frame,
    timestamp: formatSeconds(frameTimes.secondsOf(pendingFrame.frame), TIMESTAMP_FRACTION_DIGITS),
    is_sampled: pendingFrame.frame % frameStep === 0,
  };
}
