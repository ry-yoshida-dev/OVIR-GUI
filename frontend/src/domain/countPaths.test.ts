import { describe, expect, it } from "vitest";
import { countPathsOf } from "@/domain/countPaths";
import type { ClassTrack } from "@/domain/videoEvents";

function track(counts: readonly number[]): ClassTrack {
  return { className: "person", counts, peakCount: 2, keptSampleCount: 0, eventCount: 0, totalFrames: 0 };
}

const xOf = (frame: number): number => frame;
const yOf = (count: number): number => 10 - count;

describe("countPathsOf", () => {
  it("steps where the count changes and ends with the last sample", () => {
    const paths = countPathsOf(
      track([1, 1, 2]),
      { sampleFrames: [0, 10, 20], sampleEndFrames: [10, 20, 30] },
      xOf,
      yOf,
    );
    expect(paths.line).toBe("M0.00 9.00 H20.00 V8.00 H30.00");
    expect(paths.area).toBe("M0.00 9.00 H20.00 V8.00 H30.00 V10.00 H0.00 Z");
  });

  it("breaks over a part of the video that was not inferred", () => {
    const paths = countPathsOf(track([1, 1]), { sampleFrames: [0, 500], sampleEndFrames: [10, 510] }, xOf, yOf);
    expect(paths.line).toBe("M0.00 9.00 H10.00 M500.00 9.00 H510.00");
  });
});
