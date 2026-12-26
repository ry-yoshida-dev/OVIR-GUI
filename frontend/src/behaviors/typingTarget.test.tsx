import { describe, expect, it } from "vitest";
import { isTyping } from "./typingTarget";

function inputOf(type: string): HTMLInputElement {
  const input = document.createElement("input");
  input.type = type;
  return input;
}

describe("isTyping", () => {
  it.each(["text", "search", "number"])("counts a %s field", (type) => {
    expect(isTyping(inputOf(type))).toBe(true);
  });

  it.each(["checkbox", "radio", "range", "file"])("leaves shortcuts working on a %s input", (type) => {
    expect(isTyping(inputOf(type))).toBe(false);
  });

  it("counts text areas and lists, but no buttons", () => {
    expect(isTyping(document.createElement("textarea"))).toBe(true);
    expect(isTyping(document.createElement("select"))).toBe(true);
    expect(isTyping(document.createElement("button"))).toBe(false);
  });
});
