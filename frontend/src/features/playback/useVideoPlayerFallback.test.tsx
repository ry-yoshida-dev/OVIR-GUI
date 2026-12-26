import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import type { CurrentPicture, PlaybackValue } from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";
import { useVideoPlayerFallback } from "./useVideoPlayerFallback";

const ERROR = new Error("no supported streams");
const call: Call = async (action) => {
  await action();
  return true;
};

function video(playback: PlaybackValue): CurrentPicture {
  return {
    path: "/clip.mp4",
    name: "clip.mp4",
    kind: "video",
    frame: 0,
    version: "1",
    width: 64,
    height: 48,
    frame_count: 50,
    fps: 10,
    is_frame_rate_constant: true,
    playback,
    playback_failure: playback === "failed" ? "No space left on device" : null,
    timestamp: null,
    is_sampled: true,
    error: null,
    is_brightness_adjusted: false,
  };
}

function rendered(playback: PlaybackValue) {
  const warn = vi.fn<(text: string) => void>();
  const hook = renderHook((props: { playback: PlaybackValue }) => useVideoPlayerFallback(video(props.playback), false, call, warn), {
    initialProps: { playback },
  });
  return { ...hook, warn };
}

beforeEach(() => {
  vi.spyOn(api, "preparePlayback").mockResolvedValue(undefined);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("useVideoPlayerFallback", () => {
  it("plays the converted video once a retry made it", () => {
    const { result, rerender, warn } = rendered("none");
    act(() => result.current.onVideoPlayerFailed(ERROR));
    rerender({ playback: "failed" });
    expect(result.current.isVideoPlayerUsed).toBe(false);
    act(() => result.current.onRetryConversion());
    expect(api.preparePlayback).toHaveBeenCalledTimes(2);
    rerender({ playback: "preparing" });
    expect(result.current.isVideoPlayerUsed).toBe(false);
    rerender({ playback: "ready" });
    expect(result.current.isVideoPlayerUsed).toBe(true);
    expect(warn).not.toHaveBeenCalled();
  });

  it("neither converts nor warns by itself after the page is opened on a failed video", () => {
    const { result, warn } = rendered("failed");
    act(() => result.current.onVideoPlayerFailed(ERROR));
    expect(result.current.isVideoPlayerUsed).toBe(false);
    expect(api.preparePlayback).not.toHaveBeenCalled();
    expect(warn).not.toHaveBeenCalled();
  });

  it("warns when even the converted video cannot be played", () => {
    const { result, warn } = rendered("ready");
    act(() => result.current.onVideoPlayerFailed(ERROR));
    expect(warn).toHaveBeenCalledOnce();
  });
});
