import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { CurrentPicture } from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";
import { usePlaybackSync } from "./usePlaybackSync";

const VIDEO = "/media/clip.mp4";

function video(path: string, frame: number): CurrentPicture {
  return {
    path,
    name: "clip.mp4",
    kind: "video",
    frame,
    version: "1",
    width: 64,
    height: 48,
    frame_count: 50,
    fps: 10,
    is_frame_rate_constant: true,
    playback: "ready",
    playback_failure: null,
    timestamp: null,
    is_sampled: true,
    error: null,
    is_brightness_adjusted: false,
  };
}

interface Server {
  readonly serverCurrent: CurrentPicture | null;
  readonly isRecognitionRunning: boolean;
  readonly isAutoInferenceRunning: boolean;
}

const fetchMock = vi.fn<typeof fetch>();
const call: Call = async (action) => {
  await action();
  return true;
};

function shownRequests(): unknown[] {
  return fetchMock.mock.calls.map(([, init]) => JSON.parse(String(init?.body)));
}

function rendered(server: Server) {
  return renderHook((props: Server) => usePlaybackSync({ ...props, frameStep: 5, call }), { initialProps: server });
}

beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(() => Promise.resolve(new Response(JSON.stringify({ is_following_playback: true }))));
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("usePlaybackSync", () => {
  it("shows a frame picked in the browser until the server shows it", async () => {
    const idle = { serverCurrent: video(VIDEO, 0), isRecognitionRunning: false, isAutoInferenceRunning: false };
    const { result, rerender } = rendered(idle);
    await act(async () => result.current.seek(12, true));
    expect(result.current.current).toMatchObject({ frame: 12, timestamp: "0:01.200", is_sampled: false });
    expect(shownRequests()).toEqual([{ path: VIDEO, frame: 12, is_playing: false }]);
    rerender({ ...idle, serverCurrent: video(VIDEO, 12) });
    // The server's picture shows once it reaches the frame: a later report of another frame is not overridden.
    rerender({ ...idle, serverCurrent: video(VIDEO, 3) });
    expect(result.current.current?.frame).toBe(3);
  });

  it("returns to the frame of the server when it cannot show the one picked", async () => {
    const failing: Call = async (action) => {
      await action();
      return false;
    };
    const { result } = renderHook(() =>
      usePlaybackSync({
        serverCurrent: video(VIDEO, 3),
        isRecognitionRunning: false,
        isAutoInferenceRunning: false,
        frameStep: 5,
        call: failing,
      }),
    );
    await act(async () => result.current.seek(12, true));
    expect(result.current.current?.frame).toBe(3);
    await act(async () => expect(await result.current.show(VIDEO, 20)).toBe(false));
    expect(result.current.current?.frame).toBe(3);
  });

  it("steps from the shown frame within the video", async () => {
    const { result } = rendered({
      serverCurrent: video(VIDEO, 49),
      isRecognitionRunning: false,
      isAutoInferenceRunning: false,
    });
    await act(async () => result.current.stepFrame(5));
    expect(result.current.current?.frame).toBe(49);
    await act(async () => result.current.stepFrame(-60));
    expect(result.current.current?.frame).toBe(0);
  });

  it("runs live until the inference it started has been seen running and then ended", () => {
    const idle = { serverCurrent: video(VIDEO, 0), isRecognitionRunning: false, isAutoInferenceRunning: false };
    const { result, rerender } = rendered(idle);
    act(() => result.current.startLive(VIDEO));
    expect(result.current.live).toEqual({ serial: 1, isRunning: true, frameStep: 5 });
    expect(result.current.isLiveRunning).toBe(true);
    rerender({ ...idle, isRecognitionRunning: true });
    expect(result.current.isLiveRunning).toBe(true);
    rerender(idle);
    expect(result.current.live).toBeNull();
    expect(result.current.isLiveRunning).toBe(false);
  });

  it("follows playback while automatic inference keeps up, until another file is shown", async () => {
    const running = { serverCurrent: video(VIDEO, 0), isRecognitionRunning: false, isAutoInferenceRunning: true };
    const { result, rerender } = rendered(running);
    await act(async () => result.current.follow(1, true));
    expect(result.current.live).toEqual({ serial: 1, isRunning: true, frameStep: 5 });
    expect(shownRequests()).toEqual([{ path: VIDEO, frame: 1, is_playing: true }]);
    rerender({ ...running, serverCurrent: video("/media/other.mp4", 0) });
    expect(result.current.live).toBeNull();
  });
});
