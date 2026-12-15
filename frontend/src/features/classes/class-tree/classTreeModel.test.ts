import { describe, expect, it } from "vitest";
import type { ClassEntry } from "@/api/types";
import { parsedOrNull } from "@/domain/guards";
import { isDragPayload, rowStepsAway, shownRowsOf, type TreeRow } from "./classTreeModel";

function classOf(name: string, phrases: readonly string[]): ClassEntry {
  return { name, color: "#ffffff", phrases, references: [], exemplar_count: 0, object_count: 0, drawings: [] };
}

const CLASSES = [classOf("cat", ["cat", "kitten"]), classOf("dog", ["dog"])];
const CAT: TreeRow = { kind: "class", classIndex: 0 };
const KITTEN: TreeRow = { kind: "phrase", classIndex: 0, phraseIndex: 1 };
const DOG: TreeRow = { kind: "class", classIndex: 1 };

describe("shownRowsOf", () => {
  it("lists the prompts of the expanded classes only", () => {
    expect(shownRowsOf(CLASSES, new Set(["cat"]))).toEqual([
      CAT,
      { kind: "phrase", classIndex: 0, phraseIndex: 0 },
      KITTEN,
      DOG,
    ]);
    expect(shownRowsOf(CLASSES, new Set())).toEqual([CAT, DOG]);
  });
});

describe("rowStepsAway", () => {
  const rows = shownRowsOf(CLASSES, new Set(["cat"]));

  it("steps over the shown rows and stops at the ends", () => {
    expect(rowStepsAway(rows, KITTEN, 1)).toEqual(DOG);
    expect(rowStepsAway(rows, DOG, 1)).toEqual(DOG);
    expect(rowStepsAway(rows, CAT, -1)).toEqual(CAT);
  });

  it("starts at the near end when no row is selected", () => {
    expect(rowStepsAway(rows, null, 1)).toEqual(CAT);
    expect(rowStepsAway(rows, null, -1)).toEqual(DOG);
    expect(rowStepsAway([], null, 1)).toBeNull();
  });
});

describe("isDragPayload", () => {
  it("refuses what another page may have put into the drag", () => {
    expect(parsedOrNull(isDragPayload, '{"kind":"phrase","classIndex":0,"phraseIndex":1}')).not.toBeNull();
    expect(parsedOrNull(isDragPayload, '{"kind":"phrase","classIndex":"0"}')).toBeNull();
    expect(parsedOrNull(isDragPayload, "")).toBeNull();
  });
});
