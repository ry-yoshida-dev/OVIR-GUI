import { describe, expect, it } from "vitest";
import { isSameClassSetName } from "@/domain/classSetNames";

describe("isSameClassSetName", () => {
  it("treats names differing only in case or surrounding spaces as one set", () => {
    expect(isSameClassSetName("Cars", " cars ")).toBe(true);
  });

  it("tells different names apart", () => {
    expect(isSameClassSetName("cars", "trucks")).toBe(false);
  });
});
