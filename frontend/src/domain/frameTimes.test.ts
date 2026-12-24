import { describe, expect, it } from "vitest";
import { FrameTimes } from "./frameTimes";

describe("FrameTimes", () => {
  it("spaces the frames of a constant frame rate evenly", () => {
    const times = new FrameTimes(50, 10);
    expect(times.secondsOf(25)).toBe(2.5);
    expect(times.durationSeconds).toBe(5);
    expect(times.frameAt(2)).toBe(20);
  });

  it("takes the times of a varying frame rate, both ways", () => {
    const times = new FrameTimes(4, 2, [0, 0.1, 0.2, 1.2]);
    expect([0, 1, 2, 3].map((frame) => times.secondsOf(frame))).toEqual([0, 0.1, 0.2, 1.2]);
    expect(times.durationSeconds).toBeCloseTo(1.7);
    expect(times.frameAt(0)).toBe(0);
    expect(times.frameAt(0.7)).toBeCloseTo(2.5);
    expect(times.frameAt(1.2)).toBeCloseTo(3);
    expect(times.frameAt(times.durationSeconds)).toBeCloseTo(4);
  });
});
