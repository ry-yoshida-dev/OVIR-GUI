import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isFramePayload } from "@/api/payloadGuards";
import type { FramePayload, VideoFramesPayload } from "@/api/types";
import { PlaybackPosition } from "@/domain/playbackPosition";
import { recordedReply } from "@/testing/recordedReplies";
import { useVideoResults } from "./useVideoResults";

const VIDEO = "/media/clip.mp4";
const IMAGE = "/media/still.png";
const FRAME: FramePayload = recordedReply("recognized_frame_video", isFramePayload);

interface Shown {
  readonly videoPath?: string;
  readonly currentPath: string;
  readonly revision: string;
}

/** Answers waiting to be sent, with the revision each request followed. */
let requests: { readonly since: string | null; readonly answer: (response: Response) => void }[];
const onError = vi.fn<(error: unknown) => void>();

function framesOf(revision: string, since: string | null, frames: readonly number[], path = VIDEO): Response {
  const payload: VideoFramesPayload = {
    path,
    revision,
    since,
    frames: frames.map((frame) => ({ ...FRAME, path, frame, result_frame: frame })),
  };
  return new Response(JSON.stringify(payload));
}

function rendered(initialProps: Shown) {
  const position = new PlaybackPosition();
  return renderHook(
    (props: Shown) =>
      useVideoResults({ videoPath: VIDEO, ...props, isLiveRunning: false, frameStep: 5, position, onError }),
    { initialProps },
  );
}

async function pass(milliseconds: number): Promise<void> {
  await act(() => vi.advanceTimersByTimeAsync(milliseconds));
}

async function answer(index: number, response: Response): Promise<void> {
  await act(async () => {
    requests[index]?.answer(response);
    await vi.advanceTimersByTimeAsync(0);
  });
}

beforeEach(() => {
  vi.useFakeTimers();
  requests = [];
  onError.mockReset();
  vi.stubGlobal("fetch", (url: string) =>
    new Promise<Response>((resolve) => {
      requests.push({ since: new URL(url, "http://localhost").searchParams.get("since"), answer: resolve });
    }),
  );
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("useVideoResults", () => {
  it("does not load again when another picture is shown", async () => {
    const hook = rendered({ currentPath: VIDEO, revision: "a.1.2" });
    await pass(300);
    await answer(0, framesOf("a.1.2", null, [0, 5]));
    hook.rerender({ currentPath: IMAGE, revision: "a.1.2" });
    await pass(1000);
    expect(requests).toHaveLength(1);
    expect(hook.result.current?.index.recognizedFrames).toHaveLength(2);
  });

  it("adds only the frames that changed since the results it holds", async () => {
    const hook = rendered({ currentPath: VIDEO, revision: "a.1.2" });
    await pass(300);
    await answer(0, framesOf("a.1.2", null, [0, 5]));
    hook.rerender({ currentPath: VIDEO, revision: "a.1.3" });
    await pass(300);
    expect(requests.map((request) => request.since)).toEqual([null, "a.1.2"]);
    await answer(1, framesOf("a.1.3", "a.1.2", [10]));
    expect(hook.result.current?.index.recognizedFrames.map((frame) => frame.frame)).toEqual([0, 5, 10]);
  });

  it("replaces every frame when the server sends them all", async () => {
    const hook = rendered({ currentPath: VIDEO, revision: "a.1.2" });
    await pass(300);
    await answer(0, framesOf("a.1.2", null, [0, 5]));
    hook.rerender({ currentPath: VIDEO, revision: "a.2.3" });
    await pass(300);
    await answer(1, framesOf("a.2.3", null, [5]));
    expect(hook.result.current?.index.recognizedFrames.map((frame) => frame.frame)).toEqual([5]);
  });

  it("loads one at a time, the last change following the load that runs", async () => {
    const hook = rendered({ currentPath: VIDEO, revision: "a.1.1" });
    await pass(300);
    for (const revision of ["a.1.2", "a.1.3", "a.1.4"]) {
      hook.rerender({ currentPath: VIDEO, revision });
      await pass(300);
    }
    expect(requests).toHaveLength(1);
    await answer(0, framesOf("a.1.1", null, [0]));
    expect(requests.map((request) => request.since)).toEqual([null, "a.1.1"]);
    await answer(1, framesOf("a.1.4", "a.1.1", [5, 10, 15]));
    expect(hook.result.current?.index.recognizedFrames).toHaveLength(4);
    await pass(1000);
    expect(requests).toHaveLength(2);
  });

  it("tries a failed load again", async () => {
    const hook = rendered({ currentPath: VIDEO, revision: "a.1.1" });
    await pass(300);
    await answer(0, new Response("{}", { status: 500 }));
    expect(onError).toHaveBeenCalledOnce();
    await pass(2000);
    await answer(1, framesOf("a.1.1", null, [0]));
    expect(hook.result.current?.index.recognizedFrames).toHaveLength(1);
  });

  it("adds changed frames to the results they follow, though those of another video arrived meanwhile", async () => {
    const other = "/media/other.mp4";
    const hook = rendered({ currentPath: VIDEO, revision: "a.1.2" });
    await pass(300);
    await answer(0, framesOf("a.1.2", null, [0, 5]));
    hook.rerender({ videoPath: other, currentPath: other, revision: "b.1.1" });
    await pass(300);
    hook.rerender({ currentPath: VIDEO, revision: "a.1.3" });
    await pass(300);
    expect(requests.map((request) => request.since)).toEqual([null, null, "a.1.2"]);
    await answer(1, framesOf("b.1.1", null, [0], other));
    await answer(2, framesOf("a.1.3", "a.1.2", [10]));
    expect(hook.result.current?.path).toBe(VIDEO);
    expect(hook.result.current?.index.recognizedFrames.map((frame) => frame.frame)).toEqual([0, 5, 10]);
  });
});
