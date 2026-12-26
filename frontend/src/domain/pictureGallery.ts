import type { ClassColors } from "./frameView";
import {
  compareSortValues,
  type GalleryGrouping,
  type GallerySortOption,
  LOW_SCORE,
  pictureKeyOfRowKey,
  UNGROUPED_KEY,
} from "./galleryGroups";
import type { GalleryPosition } from "./galleryNavigation";
import {
  type FindingRow,
  pictureKeyOf,
  type TableRow,
} from "./resultTable";

export type PictureGallerySortValue = "uncertain" | "count" | "name";

export const PICTURE_GALLERY_SORT_OPTIONS: readonly GallerySortOption<PictureGallerySortValue>[] = [
  { value: "uncertain", label: "Confidence" },
  { value: "count", label: "Count" },
  { value: "name", label: "Name" },
];

/**
 * One picture under one group: a class it contains, every finding of it when not grouped by class, or the status of a
 * picture where nothing was found.
 */
export interface PictureTile {
  readonly key: string;
  readonly pictureKey: string;
  readonly leadRow: TableRow;
  readonly pictureRows: readonly FindingRow[];
  readonly groupRows: readonly FindingRow[];
  readonly lowestConfidence: number | null;
  readonly isUncertain: boolean;
  readonly isRejected: boolean;
}

export interface PictureGroup {
  readonly key: string;
  // Null for the group of every picture when they are not grouped by class, which has no heading.
  readonly title: string | null;
  readonly className: string | null;
  readonly color: string | null;
  readonly isStatus: boolean;
  readonly tiles: readonly PictureTile[];
}

interface PictureEntry {
  readonly pictureKey: string;
  readonly rows: TableRow[];
}

const collator = new Intl.Collator(undefined, {
  numeric: true,
  sensitivity: "base",
});

function compareByName(left: PictureTile, right: PictureTile): number {
  const compared = collator.compare(
    left.leadRow.mediaName,
    right.leadRow.mediaName,
  );
  if (compared !== 0) return compared;
  return (
    (left.leadRow.frame ?? -1) - (right.leadRow.frame ?? -1) ||
    left.leadRow.pictureOrder - right.leadRow.pictureOrder
  );
}

function compareTiles(
  left: PictureTile,
  right: PictureTile,
  sort: PictureGallerySortValue,
  isDescending: boolean,
): number {
  switch (sort) {
    case "uncertain":
      return (
        compareSortValues(left.lowestConfidence, right.lowestConfidence, isDescending) ||
        compareByName(left, right)
      );
    case "count":
      return (
        compareSortValues(left.groupRows.length, right.groupRows.length, isDescending) ||
        compareByName(left, right)
      );
    case "name":
      return isDescending ? compareByName(right, left) : compareByName(left, right);
    default: {
      const unexpected: never = sort;
      throw new TypeError(`Unexpected picture gallery sort: ${String(unexpected)}`);
    }
  }
}

function picturesOf(rows: readonly TableRow[]): PictureEntry[] {
  const entries = new Map<string, PictureEntry>();
  for (const row of rows) {
    const pictureKey = pictureKeyOf(row.path, row.frame);
    const entry = entries.get(pictureKey);
    if (entry === undefined) entries.set(pictureKey, { pictureKey, rows: [row] });
    else entry.rows.push(row);
  }
  return [...entries.values()];
}

function findingTileOf(
  pictureKey: string,
  groupKey: string,
  pictureRows: readonly FindingRow[],
  groupRows: readonly FindingRow[],
): PictureTile {
  const ordered = [...groupRows].sort(
    (left, right) => left.finding.confidence - right.finding.confidence,
  );
  const kept = ordered.filter((row) => row.finding.is_accepted);
  const lead = kept[0] ?? ordered[0];
  if (lead === undefined) throw new RangeError(`No ${groupKey} in ${pictureKey}`);
  return {
    key: `${pictureKey}|${groupKey}`,
    pictureKey,
    leadRow: lead,
    pictureRows,
    groupRows: ordered,
    lowestConfidence: lead.finding.confidence,
    isUncertain: kept.length > 0 && lead.finding.confidence < LOW_SCORE,
    isRejected: kept.length === 0,
  };
}

function statusTileOf(
  pictureKey: string,
  text: string,
  leadRow: TableRow,
  pictureRows: readonly FindingRow[],
): PictureTile {
  return {
    key: `${pictureKey}|status:${text}`,
    pictureKey,
    leadRow,
    pictureRows,
    groupRows: [],
    lowestConfidence: null,
    isUncertain: false,
    isRejected: false,
  };
}

/**
 * Groups the pictures by the classes found on them, a picture appearing once under every class it contains, or, when
 * not grouped, puts every picture once in one group without a heading; pictures where nothing reaches the minimum
 * confidence go under their status.
 */
export function buildPictureGroups(
  rows: readonly TableRow[],
  classColors: ClassColors,
  emptyText: string,
  sort: PictureGallerySortValue,
  isDescending = false,
  grouping: GalleryGrouping = "class",
): PictureGroup[] {
  const classTiles = new Map<string, PictureTile[]>();
  const statusTiles = new Map<string, PictureTile[]>();
  for (const { pictureKey, rows: pictureRows } of picturesOf(rows)) {
    const findingRows = pictureRows.filter(
      (row): row is FindingRow => row.kind === "finding",
    );
    const passingRows = findingRows.filter((row) => row.finding.is_passing);
    const lead = pictureRows[0];
    if (lead === undefined) continue;
    if (passingRows.length === 0) {
      const text = lead.kind === "status" ? lead.text : emptyText;
      const tile = statusTileOf(pictureKey, text, lead, findingRows);
      const tiles = statusTiles.get(text);
      if (tiles === undefined) statusTiles.set(text, [tile]);
      else tiles.push(tile);
      continue;
    }
    if (grouping === "none") {
      const tile = findingTileOf(pictureKey, UNGROUPED_KEY, findingRows, passingRows);
      const tiles = classTiles.get(UNGROUPED_KEY);
      if (tiles === undefined) classTiles.set(UNGROUPED_KEY, [tile]);
      else tiles.push(tile);
      continue;
    }
    const rowsByClass = new Map<string, FindingRow[]>();
    for (const row of passingRows) {
      const classRows = rowsByClass.get(row.finding.class_name);
      if (classRows === undefined) rowsByClass.set(row.finding.class_name, [row]);
      else classRows.push(row);
    }
    for (const [className, groupRows] of rowsByClass) {
      const tile = findingTileOf(pictureKey, `class:${className}`, findingRows, groupRows);
      const tiles = classTiles.get(className);
      if (tiles === undefined) classTiles.set(className, [tile]);
      else tiles.push(tile);
    }
  }
  const classOrder: string[] = [...classColors.keys()];
  const rankOf = (name: string): number => {
    const rank = classOrder.indexOf(name);
    return rank < 0 ? Number.POSITIVE_INFINITY : rank;
  };
  const classNames = [...classTiles.keys()].sort(
    (left, right) =>
      rankOf(left) - rankOf(right) || collator.compare(left, right),
  );
  const groups: PictureGroup[] = classNames.map((name) => ({
    key: grouping === "class" ? `class:${name}` : UNGROUPED_KEY,
    title: grouping === "class" ? name : null,
    className: grouping === "class" ? name : null,
    color: grouping === "class" ? (classColors.get(name) ?? null) : null,
    isStatus: false,
    tiles: (classTiles.get(name) ?? []).sort((left, right) =>
      compareTiles(left, right, sort, isDescending),
    ),
  }));
  for (const [text, tiles] of statusTiles) {
    groups.push({
      key: `status:${text}`,
      title: text,
      className: null,
      color: null,
      isStatus: true,
      tiles: tiles.sort((left, right) => compareTiles(left, right, sort, isDescending)),
    });
  }
  return groups;
}

function findTile(
  groups: readonly PictureGroup[],
  isMatch: (tile: PictureTile) => boolean,
): GalleryPosition | null {
  for (const [groupIndex, group] of groups.entries()) {
    const tileIndex = group.tiles.findIndex(isMatch);
    if (tileIndex >= 0) return { groupIndex, tileIndex };
  }
  return null;
}

/**
 * Tile holding the selected row: the one of its class, or the first tile of its picture.
 */
export function pictureTilePositionOf(
  groups: readonly PictureGroup[],
  rowKey: string | null,
): GalleryPosition | null {
  if (rowKey === null) return null;
  const pictureKey = pictureKeyOfRowKey(rowKey);
  return (
    findTile(
      groups,
      (tile) =>
        tile.leadRow.key === rowKey ||
        tile.groupRows.some((row) => row.key === rowKey),
    ) ?? findTile(groups, (tile) => tile.pictureKey === pictureKey)
  );
}
