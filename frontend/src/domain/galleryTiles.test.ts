import { describe, expect, it } from "vitest";
import {
  averageConfidence,
  galleryTileClassName,
  galleryTileTitle,
  shownGalleryRows,
  tileAt,
} from "@/domain/galleryTiles";
import type { FindingRow, StatusRow, TableRow } from "@/domain/resultTable";

const BASE = {
  path: "/pictures/a.jpg",
  frame: null,
  seconds: null,
  mediaName: "a.jpg",
  pictureOrder: 0,
  pictureWidth: 640,
  pictureHeight: 480,
  outdated: null,
  isFileChanged: false,
  scores: [],
  pictureFindings: [],
};

function findingRow(key: string, isAccepted: boolean): FindingRow {
  return {
    ...BASE,
    kind: "finding",
    key,
    finding: {
      index: 0,
      class_name: "dog",
      matched_prompt: "dog",
      matched_template: null,
      confidence: 0.5,
      box: null,
      area: null,
      is_accepted: isAccepted,
      is_passing: true,
    },
  };
}

const STATUS_ROW: StatusRow = { ...BASE, kind: "status", key: "status", text: "Not recognized", isBelowMinimum: false };

describe("shownGalleryRows", () => {
  const rows: readonly TableRow[] = [findingRow("kept", true), findingRow("rejected", false), STATUS_ROW];

  it("keeps every row while rejected findings are shown", () => {
    expect(shownGalleryRows(rows, true)).toBe(rows);
  });

  it("drops rejected findings but keeps status rows while they are hidden", () => {
    expect(shownGalleryRows(rows, false).map((row) => row.key)).toEqual(["kept", "status"]);
  });
});

describe("averageConfidence", () => {
  it("averages the confidences", () => {
    expect(averageConfidence([0.2, 0.4])).toBeCloseTo(0.3);
  });

  it("is null without confidences", () => {
    expect(averageConfidence([])).toBeNull();
  });
});

describe("tileAt", () => {
  const groups = [{ tiles: ["a", "b"] }, { tiles: ["c"] }];

  it("finds the tile at a position", () => {
    expect(tileAt(groups, { groupIndex: 1, tileIndex: 0 })).toBe("c");
  });

  it("is null without a position or outside the groups", () => {
    expect(tileAt(groups, null)).toBeNull();
    expect(tileAt(groups, { groupIndex: 2, tileIndex: 0 })).toBeNull();
    expect(tileAt(groups, { groupIndex: 0, tileIndex: 5 })).toBeNull();
  });
});

describe("galleryTileClassName", () => {
  const plain = {
    isSelected: false,
    isCurrent: false,
    isRejected: false,
    isBelowMinimum: false,
    isUncertain: false,
    isStatus: false,
  };

  it("is the bare tile class without any state", () => {
    expect(galleryTileClassName(plain)).toBe("gallery-tile");
  });

  it("adds a class per state in a fixed order", () => {
    expect(
      galleryTileClassName({
        isSelected: true,
        isCurrent: true,
        isRejected: true,
        isBelowMinimum: true,
        isUncertain: true,
        isStatus: true,
      }),
    ).toBe("gallery-tile selected current rejected below-minimum uncertain status");
  });
});

describe("galleryTileTitle", () => {
  it("lists the path, the details and nothing else for a still picture", () => {
    expect(galleryTileTitle(STATUS_ROW, ["Rejected"])).toBe("/pictures/a.jpg\nRejected");
  });

  it("adds the frame and why the result is outdated", () => {
    const row: TableRow = { ...STATUS_ROW, frame: 12, outdated: "Inferred with other classes: added cat" };
    expect(galleryTileTitle(row, [])).toBe("/pictures/a.jpg\nFrame #12\nInferred with other classes: added cat");
  });
});
