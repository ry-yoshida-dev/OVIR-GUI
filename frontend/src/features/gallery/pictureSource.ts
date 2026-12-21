import { api } from "@/api/client";
import type { MediaEntry } from "@/api/types";
import type { TableRow } from "@/domain/resultTable";

// Longer sides asked of the server, in pixels: enough for a tile and for the side panel on a dense screen.
const TILE_SIDE = 384;
const PANEL_SIDE = 768;

export function mediaByPathOf(media: readonly MediaEntry[]): ReadonlyMap<string, MediaEntry> {
  return new Map(media.map((entry) => [entry.path, entry]));
}

// The file version in the address lets the browser keep the picture instead of asking the server again.
function sourceOf({ path, frame }: TableRow, mediaByPath: ReadonlyMap<string, MediaEntry>, maxSide: number): string {
  const entry = mediaByPath.get(path);
  const version = entry?.version ?? null;
  return frame !== null && entry?.kind === "video"
    ? api.frameUrl(path, frame, version, maxSide)
    : api.imageUrl(path, version, maxSide);
}

export function tileSourceOf(row: TableRow, mediaByPath: ReadonlyMap<string, MediaEntry>): string {
  return sourceOf(row, mediaByPath, TILE_SIDE);
}

export function panelSourceOf(row: TableRow, mediaByPath: ReadonlyMap<string, MediaEntry>): string {
  return sourceOf(row, mediaByPath, PANEL_SIDE);
}
