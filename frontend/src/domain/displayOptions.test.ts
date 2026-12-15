import { describe, expect, it } from "vitest";
import { DEFAULT_DISPLAY_OPTIONS, textColorOn } from "@/domain/displayOptions";

describe("textColorOn", () => {
  it.each([
    ["#ffffff", "#000000"],
    ["#ffff00", "#000000"],
    ["#00ff00", "#ffffff"],
    ["#000000", "#ffffff"],
    ["#0000ff", "#ffffff"],
    ["#808080", "#ffffff"],
    ["#c0c0c0", "#000000"],
  ])("puts %s text in %s", (background, text) => {
    expect(textColorOn(background)).toBe(text);
  });
});

describe("DEFAULT_DISPLAY_OPTIONS", () => {
  it("hides findings below the minimum by default", () => {
    expect(DEFAULT_DISPLAY_OPTIONS.belowMinimum).toBe("hide");
  });
});
