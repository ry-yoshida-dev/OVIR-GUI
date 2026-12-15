import { describe, expect, it } from "vitest";
import { isNumber, oneOf } from "@/domain/guards";
import { restoredFrom } from "./useStoredState";

interface Layout {
  width: number;
  mode: "gallery" | "image";
}

const INITIAL: Layout = { width: 330, mode: "gallery" };
const FIELDS = { width: isNumber, mode: oneOf("gallery", "image") };

describe("restoredFrom", () => {
  it("restores the stored fields and keeps the others", () => {
    expect(restoredFrom('{"width":400}', INITIAL, FIELDS)).toEqual({ width: 400, mode: "gallery" });
  });

  it("drops only the fields that do not match", () => {
    expect(restoredFrom('{"width":"wide","mode":"image","old":1}', INITIAL, FIELDS)).toEqual({
      width: 330,
      mode: "image",
    });
  });

  it("starts over from anything that is not a stored object", () => {
    for (const stored of [null, "", "[1]", "3", "{"]) expect(restoredFrom(stored, INITIAL, FIELDS)).toBe(INITIAL);
  });
});
