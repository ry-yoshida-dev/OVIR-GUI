import { describe, expect, it } from "vitest";
import { countTicksOf } from "@/domain/countTicks";

describe("countTicksOf", () => {
  it.each([
    [0, 3, [0, 1]],
    [1, 3, [0, 1]],
    [2, 3, [0, 1, 2]],
    [7, 3, [0, 5, 10]],
    [40, 4, [0, 10, 20, 30, 40]],
    [1234, 3, [0, 500, 1000, 1500]],
  ])("covers %d with about %d whole steps", (largest, targetCount, ticks) => {
    expect(countTicksOf(largest, targetCount)).toEqual(ticks);
  });
});
