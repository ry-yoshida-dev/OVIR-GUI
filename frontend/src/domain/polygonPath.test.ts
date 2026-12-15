import { describe, expect, it } from "vitest";
import { polygonPathOf } from "@/domain/polygonPath";

describe("polygonPathOf", () => {
  it("closes every polygon", () => {
    expect(
      polygonPathOf([
        [0, 0, 10, 0, 10, 10],
        [1, 1, 2, 2],
      ]),
    ).toBe("M0,0L10,0L10,10ZM1,1L2,2Z");
  });

  it("is empty without points", () => {
    expect(polygonPathOf([])).toBe("");
    expect(polygonPathOf([[]])).toBe("");
  });
});
