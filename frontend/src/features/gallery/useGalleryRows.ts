import { useMemo } from "react";
import type { MediaEntry } from "@/api/types";
import { shownGalleryRows } from "@/domain/galleryTiles";
import type { TableRow } from "@/domain/resultTable";
import { mediaByPathOf } from "./pictureSource";

interface GalleryRows {
  /** Rows the gallery shows, without the rejected findings while those are hidden. */
  readonly shownRows: readonly TableRow[];
  /** Opened media by path, for the addresses of the tile pictures. */
  readonly mediaByPath: ReadonlyMap<string, MediaEntry>;
}

/** Rows a gallery shows and the media its tile pictures come from, kept while their inputs stay the same. */
export function useGalleryRows(
  rows: readonly TableRow[],
  isRejectedShown: boolean,
  media: readonly MediaEntry[],
): GalleryRows {
  const shownRows = useMemo(() => shownGalleryRows(rows, isRejectedShown), [rows, isRejectedShown]);
  const mediaByPath = useMemo(() => mediaByPathOf(media), [media]);
  return { shownRows, mediaByPath };
}
