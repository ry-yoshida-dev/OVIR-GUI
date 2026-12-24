import { describe, expect, it } from "vitest";
import { isConvertingText } from "@/behaviors/textConversion";

describe("isConvertingText", () => {
  it("tells keys taken by an input method from keys meant for the page", () => {
    expect(isConvertingText(new KeyboardEvent("keydown", { key: "Enter", isComposing: true }))).toBe(true);
    expect(isConvertingText(new KeyboardEvent("keydown", { key: "Enter", keyCode: 229 }))).toBe(true);
    expect(isConvertingText(new KeyboardEvent("keydown", { key: "Enter", keyCode: 13 }))).toBe(false);
  });
});
