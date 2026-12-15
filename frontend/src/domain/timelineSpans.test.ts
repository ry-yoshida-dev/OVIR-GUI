import { describe, expect, it } from "vitest";
import { joinedSpans, type TimelineSpan } from "@/domain/timelineSpans";

function span(startFrame: number, endFrame: number, value: number): TimelineSpan<number> {
  return { startFrame, endFrame, value };
}

describe("joinedSpans", () => {
  it("joins touching spans of the same value", () => {
    expect(joinedSpans([span(0, 10, 1), span(10, 20, 1), span(20, 30, 2)], 1, Math.max)).toEqual([
      span(0, 20, 1),
      span(20, 30, 2),
    ]);
  });

  it("keeps spans apart that do not touch", () => {
    expect(joinedSpans([span(0, 10, 1), span(20, 30, 1)], 5, Math.max)).toEqual([span(0, 10, 1), span(20, 30, 1)]);
  });

  it("draws neighbours that are too narrow as one with the merged value", () => {
    expect(joinedSpans([span(0, 1, 1), span(1, 2, 3), span(2, 3, 2)], 10, Math.max)).toEqual([span(0, 3, 3)]);
  });

  it("bounds the marks of a long video by the width of the timeline", () => {
    const frameCount = 130_000;
    const spans = Array.from({ length: frameCount }, (_, frame) => span(frame, frame + 1, frame % 7));
    expect(joinedSpans(spans, frameCount / 1000, Math.max).length).toBeLessThanOrEqual(1000);
  });
});
