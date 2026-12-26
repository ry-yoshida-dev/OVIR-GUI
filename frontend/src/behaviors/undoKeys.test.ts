import { describe, expect, it } from "vitest";
import { undoStepOf } from "./undoKeys";

function pressed(key: string, held: Partial<Record<"ctrlKey" | "metaKey" | "altKey" | "shiftKey", boolean>> = {}) {
  return { key, ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...held };
}

describe("undoStepOf", () => {
  it("tells undoing from redoing", () => {
    expect(undoStepOf(pressed("z", { ctrlKey: true }))).toBe("undo");
    expect(undoStepOf(pressed("Z", { metaKey: true, shiftKey: true }))).toBe("redo");
    expect(undoStepOf(pressed("y", { ctrlKey: true }))).toBe("redo");
  });

  it("leaves other keys alone", () => {
    expect(undoStepOf(pressed("z"))).toBeNull();
    expect(undoStepOf(pressed("z", { ctrlKey: true, altKey: true }))).toBeNull();
    expect(undoStepOf(pressed("p", { ctrlKey: true }))).toBeNull();
  });
});
