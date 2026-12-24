import type {
  Finding,
  PictureFindings,
  RankedScore,
  ResultsPayload,
  TaskValue,
} from "@/api/types";
import type { BelowMinimumStyle } from "./displayOptions";
import type { ColumnDefinition, ColumnKey, ResultScope } from "./resultColumns";
import { taskViewOf } from "./taskViews";
import { templateLabelOf } from "./textTemplate";
import { formatSeconds } from "./videoTime";

export type {
  ColumnDefinition,
  ColumnKey,
  ColumnKind,
  ResultScope,
} from "./resultColumns";

export function columnsOf(
  task: TaskValue,
  scope: ResultScope,
): readonly ColumnDefinition[] {
  const columns = taskViewOf(task).columns;
  return scope === "videos"
    ? columns
    : columns.filter((column) => column.key !== "frame");
}

export function isRowInScope(row: TableRow, scope: ResultScope): boolean {
  return scope === "videos"
    ? row.frame !== null && row.kind === "finding"
    : row.frame === null;
}

export function filterOfScope(
  filter: TableFilter,
  scope: ResultScope,
): TableFilter {
  if (scope === "videos" || filter.frame === undefined) return filter;
  const { frame: _frame, ...rest } = filter;
  return rest;
}

export type ColumnCondition =
  | { readonly kind: "values"; readonly values: readonly string[] }
  | { readonly kind: "range"; readonly minimum: number | null; readonly maximum: number | null };

export type TableFilter = Partial<Record<ColumnKey, ColumnCondition>>;

export interface SortOrder {
  readonly key: ColumnKey;
  readonly isDescending: boolean;
}

interface RowBase {
  readonly key: string;
  readonly path: string;
  readonly frame: number | null;
  readonly seconds: number | null;
  readonly mediaName: string;
  readonly pictureOrder: number;
  readonly pictureWidth: number;
  readonly pictureHeight: number;
  readonly outdated: string | null;
  readonly isFileChanged: boolean;
  readonly scores: readonly RankedScore[];
  // Every finding of the picture, listed or not.
  readonly pictureFindings: readonly Finding[];
}

export interface FindingRow extends RowBase {
  readonly kind: "finding";
  readonly finding: Finding;
}

export interface StatusRow extends RowBase {
  readonly kind: "status";
  readonly text: string;
  readonly isBelowMinimum: boolean;
}

export type TableRow = FindingRow | StatusRow;

export const KEPT_TEXT = "Kept";
export const REJECTED_TEXT = "Rejected";

export function pictureKeyOf(path: string, frame: number | null): string {
  return `${path}@${frame ?? ""}`;
}

export function rowKeyOf(
  path: string,
  frame: number | null,
  index: number,
): string {
  return `${pictureKeyOf(path, frame)}#${index}`;
}

export function buildRows(
  payload: ResultsPayload | null,
  belowMinimum: BelowMinimumStyle,
): TableRow[] {
  if (payload === null) return [];
  const rows: TableRow[] = [];
  payload.pictures.forEach((picture, pictureOrder) => {
    const base: RowBase = {
      key: "",
      path: picture.path,
      frame: picture.frame,
      seconds: picture.seconds,
      mediaName: picture.name,
      pictureOrder,
      pictureWidth: picture.width,
      pictureHeight: picture.height,
      outdated: picture.outdated,
      isFileChanged: picture.is_file_changed,
      scores: picture.scores,
      pictureFindings: picture.findings,
    };
    const listed =
      belowMinimum === "dim"
        ? picture.findings
        : picture.findings.filter((finding) => finding.is_passing);
    if (listed.length === 0) {
      rows.push({
        ...base,
        kind: "status",
        key: `${pictureKeyOf(picture.path, picture.frame)}#status`,
        text: taskViewOf(payload.task).emptyPictureText,
        isBelowMinimum: picture.findings.length > 0,
      });
      return;
    }
    for (const finding of listed) {
      rows.push({
        ...base,
        kind: "finding",
        key: rowKeyOf(picture.path, picture.frame, finding.index),
        finding,
      });
    }
  });
  return rows;
}

/** Value of a cell, by which rows are sorted and filtered; a status row has only its media and frame. */
export function cellValue(
  row: TableRow,
  key: ColumnKey,
): string | number | null {
  const finding = row.kind === "finding" ? row.finding : null;
  switch (key) {
    case "media":
      return row.mediaName;
    case "frame":
      return row.frame;
    case "keep":
      return finding === null ? null : finding.is_accepted ? KEPT_TEXT : REJECTED_TEXT;
    case "class":
      return finding?.class_name ?? null;
    case "prompt":
      return finding?.matched_prompt ?? null;
    case "template":
      return finding === null || finding.matched_template === null ? null : templateLabelOf(finding.matched_template);
    case "confidence":
      return finding?.confidence ?? null;
    case "area":
      return finding?.area ?? null;
    case "x1":
      return finding?.box?.[0] ?? null;
    case "y1":
      return finding?.box?.[1] ?? null;
    case "x2":
      return finding?.box?.[2] ?? null;
    case "y2":
      return finding?.box?.[3] ?? null;
    default: {
      const unexpected: never = key;
      throw new TypeError(`Unexpected column: ${String(unexpected)}`);
    }
  }
}

/**
 * Text a cell shows, which also sizes its column: numbers rounded for the column, empty where the row has no value.
 * The keep column shows a checkbox and no text.
 */
export function cellTextOf(row: TableRow, key: ColumnKey): string {
  if (key === "keep") return "";
  if (key === "frame") return frameText(row.frame, row.seconds);
  const value = cellValue(row, key);
  if (value === null) return "";
  return typeof value === "number" ? formatNumber(value, key) : value;
}

function checkOf(
  key: ColumnKey,
  condition: ColumnCondition,
): (row: TableRow) => boolean {
  if (condition.kind === "values") {
    const values = new Set(condition.values);
    return (row) => {
      const value = cellValue(row, key);
      return value !== null && values.has(String(value));
    };
  }
  const { minimum, maximum } = condition;
  return (row) => {
    const value = cellValue(row, key);
    if (value === null) return false;
    const number = Number(value);
    return (
      (minimum === null || number >= minimum) &&
      (maximum === null || number <= maximum)
    );
  };
}

export function filterRows(rows: readonly TableRow[], filter: TableFilter): readonly TableRow[] {
  const conditions = Object.entries(filter) as [ColumnKey, ColumnCondition][];
  if (conditions.length === 0) return rows;
  const checks = conditions.map(([key, condition]) => checkOf(key, condition));
  return rows.filter((row) => checks.every((check) => check(row)));
}

export function sortRows(
  rows: readonly TableRow[],
  order: SortOrder | null,
): readonly TableRow[] {
  if (order === null) return rows;
  const direction = order.isDescending ? -1 : 1;
  const collator = new Intl.Collator(undefined, {
    numeric: true,
    sensitivity: "base",
  });
  return [...rows].sort((left, right) => {
    const leftValue = cellValue(left, order.key);
    const rightValue = cellValue(right, order.key);
    if (leftValue === null || rightValue === null) {
      if (leftValue === rightValue)
        return left.pictureOrder - right.pictureOrder;
      return leftValue === null ? 1 : -1;
    }
    const compared =
      typeof leftValue === "number" && typeof rightValue === "number"
        ? leftValue - rightValue
        : collator.compare(String(leftValue), String(rightValue));
    return compared === 0
      ? left.pictureOrder - right.pictureOrder
      : compared * direction;
  });
}

/**
 * Every value the column takes in the rows, written as text, in no particular order.
 */
export function valuesOf(rows: readonly TableRow[], key: ColumnKey): Set<string> {
  const values = new Set<string>();
  for (const row of rows) {
    const value = cellValue(row, key);
    if (value !== null) values.add(String(value));
  }
  return values;
}

export function spanOf(
  rows: readonly TableRow[],
  key: ColumnKey,
): [number, number] | null {
  let minimum = Number.POSITIVE_INFINITY;
  let maximum = Number.NEGATIVE_INFINITY;
  for (const row of rows) {
    const value = cellValue(row, key);
    if (typeof value === "number") {
      minimum = Math.min(minimum, value);
      maximum = Math.max(maximum, value);
    }
  }
  return minimum <= maximum ? [minimum, maximum] : null;
}

export function listedIndices(rows: readonly TableRow[]): Map<string, Set<number>> {
  const listed = new Map<string, Set<number>>();
  for (const row of rows) {
    if (row.kind !== "finding") continue;
    const pictureKey = pictureKeyOf(row.path, row.frame);
    let indices = listed.get(pictureKey);
    if (indices === undefined) {
      indices = new Set();
      listed.set(pictureKey, indices);
    }
    indices.add(row.finding.index);
  }
  return listed;
}

/** Indices gathered per picture, in the order the pictures first appear. */
interface PictureGroup {
  readonly path: string;
  readonly frame: number | null;
  readonly indices: number[];
}

function pictureGroupOf(groups: Map<string, PictureGroup>, row: TableRow): PictureGroup {
  const pictureKey = pictureKeyOf(row.path, row.frame);
  let group = groups.get(pictureKey);
  if (group === undefined) {
    group = { path: row.path, frame: row.frame, indices: [] };
    groups.set(pictureKey, group);
  }
  return group;
}

export function groupFindings(rows: readonly TableRow[]): readonly PictureFindings[] {
  const groups = new Map<string, PictureGroup>();
  for (const row of rows) {
    if (row.kind === "finding") pictureGroupOf(groups, row).indices.push(row.finding.index);
  }
  return [...groups.values()];
}

export function isExportedRow(row: TableRow): boolean {
  return row.kind === "finding" && row.finding.is_accepted && row.finding.is_passing && !row.isFileChanged;
}

/**
 * Pictures some rows list, each with its exported findings; a picture listed without any keeps an empty list.
 */
export function listedPictures(rows: readonly TableRow[]): readonly PictureFindings[] {
  const groups = new Map<string, PictureGroup>();
  for (const row of rows) {
    const group = pictureGroupOf(groups, row);
    if (row.kind === "finding" && isExportedRow(row)) group.indices.push(row.finding.index);
  }
  return [...groups.values()];
}

export function formatNumber(value: number, key: ColumnKey): string {
  if (key === "confidence") return value.toFixed(3);
  if (key === "area" || key === "frame") return value.toFixed(0);
  return value.toFixed(1);
}

export function frameText(
  frame: number | null,
  seconds: number | null,
): string {
  if (frame === null) return "";
  return seconds === null ? `#${frame}` : `${formatSeconds(seconds)} #${frame}`;
}
