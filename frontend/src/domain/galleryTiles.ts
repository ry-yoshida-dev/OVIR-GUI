import type { GalleryPosition } from "@/domain/galleryNavigation";
import { frameText, type TableRow } from "@/domain/resultTable";

/** States of a gallery tile that its look depends on. */
export interface GalleryTileStates {
  readonly isSelected: boolean;
  readonly isCurrent: boolean;
  readonly isRejected: boolean;
  readonly isBelowMinimum: boolean;
  readonly isUncertain: boolean;
  /** The tile stands for a picture without findings, such as one not recognized yet. */
  readonly isStatus: boolean;
}

/** Rows a gallery shows: every row, or without the rejected findings while those are hidden. */
export function shownGalleryRows(rows: readonly TableRow[], isRejectedShown: boolean): readonly TableRow[] {
  if (isRejectedShown) return rows;
  return rows.filter((row) => row.kind !== "finding" || row.finding.is_accepted);
}

/** Mean of the confidences of a gallery group; null for a group without any. */
export function averageConfidence(confidences: readonly number[]): number | null {
  if (confidences.length === 0) return null;
  return confidences.reduce((total, value) => total + value, 0) / confidences.length;
}

/** Tile at a position of a gallery; null when there is no position or it lies outside the groups. */
export function tileAt<Tile>(
  groups: readonly { readonly tiles: readonly Tile[] }[],
  position: GalleryPosition | null,
): Tile | null {
  if (position === null) return null;
  return groups[position.groupIndex]?.tiles[position.tileIndex] ?? null;
}

/** Class list of a gallery tile in these states. */
export function galleryTileClassName(states: GalleryTileStates): string {
  return [
    "gallery-tile",
    states.isSelected ? "selected" : "",
    states.isCurrent ? "current" : "",
    states.isRejected ? "rejected" : "",
    states.isBelowMinimum ? "below-minimum" : "",
    states.isUncertain ? "uncertain" : "",
    states.isStatus ? "status" : "",
  ]
    .filter((name) => name !== "")
    .join(" ");
}

/**
 * Tooltip of a gallery tile: the picture's path and frame, the given details, and the classes it was inferred with
 * when those have changed since.
 */
export function galleryTileTitle(row: TableRow, details: readonly string[]): string {
  const lines: string[] = [row.path];
  const frame = frameText(row.frame, row.seconds);
  if (frame !== "") lines.push(`Frame ${frame}`);
  lines.push(...details);
  if (row.outdated !== null) lines.push(`Inferred with other classes: ${row.outdated}`);
  return lines.join("\n");
}
