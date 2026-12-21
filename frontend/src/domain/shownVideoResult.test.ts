import { describe, expect, it } from "vitest";
import type { FramePayload } from "@/api/types";
import { FrameResultIndex } from "@/domain/frameResultIndex";
import { shownVideoResultOf } from "@/domain/shownVideoResult";

const PATH = "/videos/a.mp4";

function frameAt(frame: number, overrides: Partial<FramePayload> = {}): FramePayload {
  return {
    path: PATH,
    frame,
    task: "detection",
    result_frame: frame,
    is_recognized: true,
    is_exact: true,
    outdated: null,
    findings: [],
    scores: [],
    compared: null,
    ...overrides,
  };
}

describe("shownVideoResultOf", () => {
  const results = new FrameResultIndex({ path: PATH, frames: [frameAt(0), frameAt(10), frameAt(20)] });

  it("takes the result of the frame from the index", () => {
    expect(shownVideoResultOf(results, null, 10, false)?.frame).toBe(10);
  });

  it("has nothing between samples unless interpolating", () => {
    expect(shownVideoResultOf(results, null, 5, false)).toBeNull();
    expect(shownVideoResultOf(results, null, 5, true)).not.toBeNull();
  });

  it("falls back to the sent frame result inferred on exactly that frame", () => {
    const sent = frameAt(7);
    expect(shownVideoResultOf(null, sent, 7, false)).toBe(sent);
    expect(shownVideoResultOf(null, frameAt(7, { is_exact: false }), 7, false)).toBeNull();
    expect(shownVideoResultOf(null, sent, 8, false)).toBeNull();
  });
});
