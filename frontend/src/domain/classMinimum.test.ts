import { describe, expect, it } from "vitest";
import { classMinimumOf } from "@/domain/classMinimum";

describe("classMinimumOf", () => {
  const thresholds = { default_minimum: 0.3, class_minimums: { cat: 0 }, prompt_minimums: {} };

  it("takes the minimum of the class, even zero, before the one for every class", () => {
    expect(classMinimumOf(thresholds, "cat")).toBe(0);
    expect(classMinimumOf(thresholds, "dog")).toBe(0.3);
  });

  it("finds no minimum for a class named like something every object has", () => {
    expect(classMinimumOf(thresholds, "constructor")).toBe(0.3);
  });
});
