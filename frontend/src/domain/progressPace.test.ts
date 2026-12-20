import { describe, expect, it } from "vitest";
import { ProgressPace, remainingTimeText } from "./progressPace";

describe("ProgressPace", () => {
  it("waits until the count went up twice", () => {
    const pace = new ProgressPace();
    pace.record(1, 100, 0);
    pace.record(2, 100, 1000);
    expect(pace.remainingMilliseconds()).toBeNull();
    pace.record(3, 100, 2000);
    expect(pace.remainingMilliseconds()).toBe(97_000);
  });

  it("follows the recent speed rather than the one at the start", () => {
    const pace = new ProgressPace();
    for (let count = 1; count <= 10; count += 1) pace.record(count, 100, count * 1000);
    for (let count = 11; count <= 50; count += 1) pace.record(count, 100, 10_000 + (count - 10) * 2000);
    expect(pace.remainingMilliseconds()).toBe(100_000);
  });

  it("still measures a run whose pictures take longer than the window", () => {
    const pace = new ProgressPace();
    pace.record(1, 10, 0);
    pace.record(2, 10, 60_000);
    pace.record(3, 10, 120_000);
    expect(pace.remainingMilliseconds()).toBe(420_000);
  });

  it("starts over when another run begins", () => {
    const pace = new ProgressPace();
    pace.record(5, 10, 0);
    pace.record(6, 10, 1000);
    pace.record(7, 10, 2000);
    pace.record(1, 10, 3000);
    expect(pace.remainingMilliseconds()).toBeNull();
    pace.record(2, 20, 4000);
    pace.record(3, 20, 5000);
    expect(pace.remainingMilliseconds()).toBeNull();
  });
});

describe("remainingTimeText", () => {
  it("rounds up to whole minutes and adds hours past an hour", () => {
    expect(remainingTimeText(20_000)).toBe("< 1 min left");
    expect(remainingTimeText(61_000)).toBe("2 min left");
    expect(remainingTimeText(3 * 60_000)).toBe("3 min left");
    expect(remainingTimeText(80 * 60_000)).toBe("1 h 20 min left");
    expect(remainingTimeText(120 * 60_000)).toBe("2 h left");
  });
});
