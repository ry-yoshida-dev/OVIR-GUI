import { describe, expect, it } from "vitest";
import type { ClassEntry } from "@/api/types";
import { parsedOrNull } from "@/domain/guards";
import { classRunsOf, contentsTextOf, followedRow, isDragPayload, removalOf, rowStepsAway, shownRowsOf, type TreeRow } from "./classTreeModel";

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

describe("followedRow", () => {
  const [cat, dog] = [classOf("cat", ["cat", "kitten"]), classOf("dog", ["dog"])];

  it("stays on the class and prompt when others return before them", () => {
    expect(followedRow({ kind: "class", classIndex: 0 }, [dog], [cat, dog])).toEqual(DOG);
    expect(
      followedRow({ kind: "phrase", classIndex: 0, phraseIndex: 0 }, [classOf("cat", ["kitten"])], [cat]),
    ).toEqual(KITTEN);
  });

  it("stays on a renamed class and prompt", () => {
    expect(followedRow(DOG, CLASSES, [cat, classOf("puppy", ["dog"])])).toEqual(DOG);
    expect(followedRow(KITTEN, CLASSES, [classOf("cat", ["cat", "tabby"]), dog])).toEqual(KITTEN);
  });

  it("lets go of a row that is gone", () => {
    expect(followedRow(CAT, CLASSES, [dog])).toBeNull();
    expect(followedRow(KITTEN, CLASSES, [classOf("cat", ["cat"]), dog])).toBeNull();
    expect(
      followedRow({ kind: "reference", classIndex: 0, name: "a.png", digest: "a" }, CLASSES, [cat, dog]),
    ).toBeNull();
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

describe("removalOf", () => {
  it("names what is removed, so an earlier removal cannot move it onto the next row", () => {
    expect(removalOf({ kind: "class", classIndex: 1 }, CLASSES)?.class_names).toEqual(["dog"]);
    expect(removalOf({ kind: "phrase", classIndex: 0, phraseIndex: 1 }, CLASSES)?.phrases).toEqual([
      { class_name: "cat", phrase: "kitten" },
    ]);
    expect(removalOf({ kind: "class", classIndex: 2 }, CLASSES)).toBeNull();
  });
});

describe("contentsTextOf", () => {
  it("names only what the class holds", () => {
    expect(contentsTextOf(classOf("cat", ["cat"]))).toBe("1 prompt");
    expect(contentsTextOf(classOf("cat", []))).toBeNull();
    const reference = { name: "cat.png", digest: "abc" } as unknown as ClassEntry["references"][number];
    const drawing = {} as ClassEntry["drawings"][number];
    expect(contentsTextOf({ ...classOf("cat", ["cat", "kitten"]), references: [reference], drawings: [drawing, drawing] })).toBe(
      "2 prompts, 1 reference image and 2 drawings",
    );
    expect(contentsTextOf({ ...classOf("cat", []), drawings: [drawing] })).toBe("1 drawing");
  });
});

describe("classRunsOf", () => {
  it("splits the classes around those drawn whole", () => {
    expect(classRunsOf(6, (index) => index === 2 || index === 3)).toEqual([
      { first: 0, count: 2, isWhole: false },
      { first: 2, count: 1, isWhole: true },
      { first: 3, count: 1, isWhole: true },
      { first: 4, count: 2, isWhole: false },
    ]);
    expect(classRunsOf(0, () => false)).toEqual([]);
  });
});
