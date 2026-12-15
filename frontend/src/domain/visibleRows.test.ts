import { describe, expect, it } from "vitest";
import { scrollTopShowing, visibleRowsOf } from "@/domain/visibleRows";

describe("visibleRowsOf", () => {
  it("takes the rows in view and some beyond both edges", () => {
    expect(visibleRowsOf({ top: 1000, height: 100 }, 10, 500, 5)).toEqual({ first: 95, last: 115 });
  });

  it("stays inside the list", () => {
    expect(visibleRowsOf({ top: 0, height: 100 }, 10, 4, 5)).toEqual({ first: 0, last: 4 });
  });

  it("takes nothing but the rows near the edge when the list is scrolled past", () => {
    expect(visibleRowsOf({ top: 5000, height: 100 }, 10, 20, 5)).toEqual({ first: 20, last: 20 });
    expect(visibleRowsOf({ top: -5000, height: 100 }, 10, 20, 5)).toEqual({ first: 0, last: 0 });
  });
});

describe("scrollTopShowing", () => {
  it.each([
    ["stays when the row is in view", 5, 0, 0],
    ["moves up to a row above", 2, 50, 20],
    ["moves down until a row below ends at the edge", 20, 0, 130],
  ])("%s", (_name, row, scrollTop, shown) => {
    expect(scrollTopShowing({ top: 20 + row * 10, height: 10 }, 20, { scrollTop, clientHeight: 100 })).toBe(shown);
  });
});
