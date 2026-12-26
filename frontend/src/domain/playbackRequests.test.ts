import { describe, expect, it } from "vitest";
import type { CurrentPicture } from "@/api/types";
import { FrameTimes } from "@/domain/frameTimes";
import {
  isInferAllLive,
  isPlaybackFollowed,
  NO_PLAYBACK_REQUESTS,
  type PlaybackRequestAction,
  type PlaybackRequests,
  playbackRequestsReducer,
  shownPicture,
} from "@/domain/playbackRequests";

const VIDEO = "/media/clip.mp4";
const OTHER = "/media/other.mp4";
const TIMES = new FrameTimes(100, 10);

function after(...actions: readonly PlaybackRequestAction[]): PlaybackRequests {
  return actions.reduce(playbackRequestsReducer, NO_PLAYBACK_REQUESTS);
}

function observed(path: string | null, frame: number | null, isRecognitionRunning = false): PlaybackRequestAction {
  return { type: "observed", current: path === null ? null : { path, frame }, isRecognitionRunning };
}

function video(frame: number): CurrentPicture {
  return {
    path: VIDEO,
    name: "clip.mp4",
    kind: "video",
    frame,
    version: "1",
    width: 64,
    height: 48,
    frame_count: 100,
    fps: 10,
    is_frame_rate_constant: true,
    playback: "ready",
    playback_failure: null,
    timestamp: "0:00.000",
    is_sampled: true,
    error: null,
    is_brightness_adjusted: false,
  };
}

describe("pending frame", () => {
  it("is kept until the server shows it", () => {
    const sought = after({ type: "sought", path: VIDEO, frame: 7 });
    expect(playbackRequestsReducer(sought, observed(VIDEO, 3))).toBe(sought);
    expect(playbackRequestsReducer(sought, observed(VIDEO, 7)).pendingFrame).toBeNull();
  });

  it("is dropped when the server shows another file, but not when it shows nothing", () => {
    const sought = after({ type: "sought", path: VIDEO, frame: 7 });
    expect(playbackRequestsReducer(sought, observed(OTHER, 7)).pendingFrame).toBeNull();
    expect(playbackRequestsReducer(sought, observed(null, null)).pendingFrame).toEqual({ path: VIDEO, frame: 7 });
  });

  it("is not set by showing a file without a frame", () => {
    expect(after({ type: "shown", path: VIDEO, frame: null })).toBe(NO_PLAYBACK_REQUESTS);
    expect(after({ type: "shown", path: VIDEO, frame: 2 }).pendingFrame).toEqual({ path: VIDEO, frame: 2 });
  });
});

describe("live run over the whole video", () => {
  it("lasts until the server was seen busy and then idle", () => {
    const started = after({ type: "liveStarted", path: VIDEO });
    expect(started.live).toEqual({ path: VIDEO, serial: 1, isBusySeen: false });
    expect(isInferAllLive(started, false)).toBe(true);
    const busy = playbackRequestsReducer(started, observed(VIDEO, 0, true));
    expect(busy.live?.isBusySeen).toBe(true);
    expect(isInferAllLive(busy, true)).toBe(true);
    expect(playbackRequestsReducer(busy, observed(VIDEO, 0, true))).toBe(busy);
    expect(playbackRequestsReducer(busy, observed(VIDEO, 0, false)).live).toBeNull();
  });

  it("ends when another file is shown", () => {
    const started = after({ type: "liveStarted", path: VIDEO });
    expect(playbackRequestsReducer(started, observed(OTHER, 0)).live).toBeNull();
    expect(playbackRequestsReducer(started, observed(null, null)).live).toBeNull();
  });
});

describe("followed playback", () => {
  it("keeps its run while the same video plays on, with a new serial for each call", () => {
    const first = after({ type: "followed", path: VIDEO, frame: 1, isAutoInferenceRunning: true });
    expect(first.follow).toEqual({ path: VIDEO, serial: 1, isFollowed: true });
    const second = playbackRequestsReducer(first, {
      type: "followed",
      path: VIDEO,
      frame: 2,
      isAutoInferenceRunning: false,
    });
    expect(second.follow).toBe(first.follow);
    expect(second.serial).toBe(2);
    expect(second.pendingFrame).toEqual({ path: VIDEO, frame: 2 });
  });

  it("takes whether the server follows from its reply for the same video only", () => {
    const followed = after({ type: "followed", path: VIDEO, frame: 1, isAutoInferenceRunning: true });
    const declined = playbackRequestsReducer(followed, { type: "followReplied", path: VIDEO, isFollowed: false });
    expect(declined.follow?.isFollowed).toBe(false);
    expect(isPlaybackFollowed(declined, true)).toBe(false);
    expect(playbackRequestsReducer(followed, { type: "followReplied", path: OTHER, isFollowed: false })).toBe(followed);
  });

  it("is followed only while automatic inference runs", () => {
    const followed = after({ type: "followed", path: VIDEO, frame: 1, isAutoInferenceRunning: true });
    expect(isPlaybackFollowed(followed, true)).toBe(true);
    expect(isPlaybackFollowed(followed, false)).toBe(false);
  });

  it("stops at a seek and when another file is shown", () => {
    const followed = after({ type: "followed", path: VIDEO, frame: 1, isAutoInferenceRunning: true });
    expect(playbackRequestsReducer(followed, { type: "sought", path: VIDEO, frame: 5 }).follow).toBeNull();
    expect(playbackRequestsReducer(followed, observed(OTHER, null)).follow).toBeNull();
  });

  it("shares serials with live runs", () => {
    const requests = after(
      { type: "liveStarted", path: VIDEO },
      { type: "followed", path: VIDEO, frame: 1, isAutoInferenceRunning: true },
    );
    expect(requests.live?.serial).toBe(1);
    expect(requests.follow?.serial).toBe(2);
  });
});

describe("shownPicture", () => {
  it("shows the pending frame of the shown video with its timestamp and sampling", () => {
    expect(shownPicture(video(0), { path: VIDEO, frame: 25 }, 5, TIMES)).toEqual({
      ...video(0),
      frame: 25,
      timestamp: "0:02.500",
      is_sampled: true,
    });
    expect(shownPicture(video(0), { path: VIDEO, frame: 26 }, 5, TIMES)?.is_sampled).toBe(false);
  });

  it("shows the server's picture for another file, an image or nothing pending", () => {
    const current = video(3);
    expect(shownPicture(current, null, 1, TIMES)).toBe(current);
    expect(shownPicture(current, { path: OTHER, frame: 9 }, 1, TIMES)).toBe(current);
    const image: CurrentPicture = { ...current, kind: "image", frame: null };
    expect(shownPicture(image, { path: VIDEO, frame: 9 }, 1, TIMES)).toBe(image);
    expect(shownPicture(null, { path: VIDEO, frame: 9 }, 1, TIMES)).toBeNull();
  });
});
