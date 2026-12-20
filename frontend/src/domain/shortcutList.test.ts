import { describe, expect, it } from "vitest";
import { shortcutColumns } from "./shortcutList";

describe("shortcutColumns", () => {
  const actions = (isApple: boolean) =>
    [...shortcutColumns(isApple).left, ...shortcutColumns(isApple).right].flatMap((group) => group.entries);

  it("writes Command shortcuts the way the platform does", () => {
    expect(actions(true)[0]?.keys).toEqual([["⌘1", "⌘2", "⌘3"]]);
    expect(actions(false)[0]?.keys).toEqual([["Ctrl+1", "Ctrl+2", "Ctrl+3"]]);
    expect(actions(false).find((entry) => entry.action === "Undo or redo")?.keys).toEqual([["Ctrl+Z", "Ctrl+Shift+Z"]]);
  });

  it("names every group once", () => {
    const titles = [...shortcutColumns(true).left, ...shortcutColumns(true).right].map((group) => group.title);
    expect(new Set(titles).size).toBe(titles.length);
  });
});
