import { describe, expect, it } from "vitest";
import { isDeepEqual } from "./deepEquality";

describe("isDeepEqual", () => {
  it("compares nested data, ignoring the order of keys", () => {
    expect(isDeepEqual({ a: [1, { b: null }], c: 2 }, { c: 2, a: [1, { b: null }] })).toBe(true);
  });

  it("tells different data apart", () => {
    expect(isDeepEqual({ a: 1 }, { a: 1, b: 2 })).toBe(false);
    expect(isDeepEqual({ a: undefined }, { b: undefined })).toBe(false);
    expect(isDeepEqual([1, 2], [2, 1])).toBe(false);
    expect(isDeepEqual([], {})).toBe(false);
    expect(isDeepEqual(null, {})).toBe(false);
  });
});
