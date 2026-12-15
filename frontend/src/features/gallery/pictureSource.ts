import { api } from "@/api/client";
import type { TableRow } from "@/domain/resultTable";

// Longer sides asked of the server, in pixels: enough for a tile and for the side panel on a dense screen.
const TILE_SIDE = 384;
const PANEL_SIDE = 768;

function sourceOf({ path, frame }: TableRow, videoPaths: ReadonlySet<string>, maxSide: number): string {
  return frame !== null && videoPaths.has(path)
    ? api.frameUrl(path, frame, null, maxSide)
    : api.imageUrl(path, null, maxSide);
}

export function tileSourceOf(row: TableRow, videoPaths: ReadonlySet<string>): string {
  return sourceOf(row, videoPaths, TILE_SIDE);
}

export function panelSourceOf(row: TableRow, videoPaths: ReadonlySet<string>): string {
  return sourceOf(row, videoPaths, PANEL_SIDE);
}
