import { describe, expect, it } from "vitest";
import { commandKeyText, shortcutText } from "./shortcutText";

describe("shortcutText", () => {
  it("writes the Command sign before the key on Apple machines", () => {
    expect(shortcutText("1", false, true)).toBe("⌘1");
    expect(shortcutText("Z", true, true)).toBe("⇧⌘Z");
    expect(commandKeyText(true)).toBe("⌘");
  });

  it("writes Ctrl and Shift out elsewhere", () => {
    expect(shortcutText("E", false, false)).toBe("Ctrl+E");
    expect(shortcutText("Z", true, false)).toBe("Ctrl+Shift+Z");
    expect(commandKeyText(false)).toBe("Ctrl");
  });
});
