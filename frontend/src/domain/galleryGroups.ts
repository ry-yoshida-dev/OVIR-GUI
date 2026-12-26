import type { Finding, RankedScore } from "@/api/types";
import type { ClassColors } from "./frameView";
import {
  type FindingRow,
  pictureKeyOf,
  type StatusRow,
  type TableRow,
} from "./resultTable";

export type GallerySortValue = "uncertain" | "score" | "name";

/**
 * One way to order a gallery.
 */
export interface GallerySortOption<Sort extends string> {
  readonly value: Sort;
  readonly label: string;
}

/**
 * The order of a gallery: what it sorts by, and whether from the largest.
 */
export interface GallerySortOrder<Sort extends string> {
  readonly value: Sort;
  readonly isDescending: boolean;
}

/**
 * Compares two values of a gallery order, the tiles without one last in either direction.
 */
export function compareSortValues(
  left: number | null,
  right: number | null,
  isDescending: boolean,
): number {
  if (left === null || right === null) {
    if (left === right) return 0;
    return left === null ? 1 : -1;
  }
  return isDescending ? right - left : left - right;
}

export const GALLERY_SORT_OPTIONS: readonly GallerySortOption<GallerySortValue>[] = [
  { value: "uncertain", label: "Confidence gap" },
  { value: "score", label: "Confidence" },
  { value: "name", label: "Name" },
];

export const SMALL_MARGIN = 0.1;
export const LOW_SCORE = 0.5;

export interface GalleryTile {
  readonly row: TableRow;
  readonly pictureKey: string;
  readonly finding: Finding | null;
  readonly scores: readonly RankedScore[];
  readonly runnerUp: RankedScore | null;
  readonly margin: number | null;
  readonly isUncertain: boolean;
}

/** Whether a gallery puts its pictures under the classes found on them, or shows each picture once. */
export type GalleryGrouping = "class" | "none";

export const GALLERY_GROUPING_OPTIONS: readonly { readonly value: GalleryGrouping; readonly label: string }[] = [
  { value: "class", label: "Class" },
  { value: "none", label: "None" },
];

/** Key and heading of the group holding every picture with a finding when pictures are not grouped by class. */
export const UNGROUPED_KEY = "pictures";

export interface GalleryGroup {
  readonly key: string;
  // Null for the group of every picture when they are not grouped by class, which has no heading.
  readonly title: string | null;
  readonly color: string | null;
  readonly isStatus: boolean;
  readonly tiles: readonly GalleryTile[];
}

const collator = new Intl.Collator(undefined, {
  numeric: true,
  sensitivity: "base",
});

function findingTileOf(row: FindingRow): GalleryTile {
  const runnerUp =
    row.scores.find((score) => score.class_name !== row.finding.class_name) ??
    null;
  const margin =
    runnerUp === null ? null : row.finding.confidence - runnerUp.score;
  return {
    row,
    pictureKey: pictureKeyOf(row.path, row.frame),
    finding: row.finding,
    scores: row.scores,
    runnerUp,
    margin,
    isUncertain:
      row.finding.confidence < LOW_SCORE ||
      (margin !== null && margin < SMALL_MARGIN),
  };
}

function statusTileOf(row: StatusRow): GalleryTile {
  return {
    row,
    pictureKey: pictureKeyOf(row.path, row.frame),
    finding: null,
    scores: row.scores,
    runnerUp: row.scores[1] ?? null,
    margin: null,
    isUncertain: false,
  };
}

function compareByName(left: GalleryTile, right: GalleryTile): number {
  const compared = collator.compare(left.row.mediaName, right.row.mediaName);
  if (compared !== 0) return compared;
  return (
    (left.row.frame ?? -1) - (right.row.frame ?? -1) ||
    left.row.pictureOrder - right.row.pictureOrder
  );
}

function certaintyOf(tile: GalleryTile): number | null {
  return tile.margin ?? tile.finding?.confidence ?? null;
}

function compareTiles(
  left: GalleryTile,
  right: GalleryTile,
  sort: GallerySortValue,
  isDescending: boolean,
): number {
  switch (sort) {
    case "uncertain":
      return (
        compareSortValues(certaintyOf(left), certaintyOf(right), isDescending) ||
        compareByName(left, right)
      );
    case "score":
      return (
        compareSortValues(
          left.finding?.confidence ?? null,
          right.finding?.confidence ?? null,
          isDescending,
        ) || compareByName(left, right)
      );
    case "name":
      return isDescending ? compareByName(right, left) : compareByName(left, right);
    default: {
      const unexpected: never = sort;
      throw new TypeError(`Unexpected gallery sort: ${String(unexpected)}`);
    }
  }
}

// Keeps the class a picture is best shown under once it has a single tile: a passing one, then the most confident.
function replaceIfBetter(tiles: GalleryTile[] | undefined, index: number, row: FindingRow): void {
  if (tiles === undefined) return;
  const current = tiles[index]?.finding;
  if (current === undefined || current === null) return;
  const isBetter =
    row.finding.is_passing === current.is_passing
      ? row.finding.confidence > current.confidence
      : row.finding.is_passing;
  if (isBetter) tiles[index] = findingTileOf(row);
}

/**
 * Groups classified pictures under the classes they were given, or, when not grouped, puts every picture once in one
 * group without a heading; pictures without a class stay under their status.
 */
export function buildGalleryGroups(
  rows: readonly TableRow[],
  classColors: ClassColors,
  sort: GallerySortValue,
  isDescending = false,
  grouping: GalleryGrouping = "class",
): GalleryGroup[] {
  const classOrder: string[] = [...classColors.keys()];
  const classGroups = new Map<string, GalleryTile[]>();
  const statusGroups = new Map<string, GalleryTile[]>();
  // Position of each tile in its group: searching a group of 20,000 pictures for every finding would take seconds.
  const tileIndices = new Map<string, number>();
  for (const row of rows) {
    if (
      row.kind === "finding" &&
      !row.finding.is_passing &&
      row.finding.class_name !== row.scores[0]?.class_name
    )
      continue;
    if (row.kind === "status" && row.isBelowMinimum) continue;
    const groupKey =
      row.kind === "status" ? row.text : grouping === "class" ? row.finding.class_name : UNGROUPED_KEY;
    const tileKey = `${pictureKeyOf(row.path, row.frame)}|${groupKey}`;
    const heldIndex = tileIndices.get(tileKey);
    if (heldIndex !== undefined) {
      if (row.kind === "finding" && grouping === "none") replaceIfBetter(classGroups.get(groupKey), heldIndex, row);
      continue;
    }
    const target = row.kind === "finding" ? classGroups : statusGroups;
    const tile =
      row.kind === "finding" ? findingTileOf(row) : statusTileOf(row);
    const tiles = target.get(groupKey);
    tileIndices.set(tileKey, tiles?.length ?? 0);
    if (tiles === undefined) target.set(groupKey, [tile]);
    else tiles.push(tile);
  }
  const rankOf = (name: string): number => {
    const rank = classOrder.indexOf(name);
    return rank < 0 ? Number.POSITIVE_INFINITY : rank;
  };
  const classNames = [...classGroups.keys()].sort(
    (left, right) =>
      rankOf(left) - rankOf(right) || collator.compare(left, right),
  );
  const groups: GalleryGroup[] = classNames.map((name) => ({
    key: grouping === "class" ? `class:${name}` : UNGROUPED_KEY,
    title: grouping === "class" ? name : null,
    color: grouping === "class" ? (classColors.get(name) ?? null) : null,
    isStatus: false,
    tiles: (classGroups.get(name) ?? []).sort((left, right) =>
      compareTiles(left, right, sort, isDescending),
    ),
  }));
  for (const [text, tiles] of statusGroups) {
    groups.push({
      key: `status:${text}`,
      title: text,
      color: null,
      isStatus: true,
      tiles: tiles.sort((left, right) => compareTiles(left, right, sort, isDescending)),
    });
  }
  return groups;
}

export function pictureKeyOfRowKey(rowKey: string): string {
  const separator = rowKey.lastIndexOf("#");
  return separator < 0 ? rowKey : rowKey.slice(0, separator);
}
