import { useAsyncResource } from "@/behaviors/useAsyncResource";
import { type MaskOutlineCache, type MaskOutlines, outlineKeyOf } from "@/domain/maskOutlineCache";
import type { TableRow } from "@/domain/resultTable";

// Tiles scrolled past within this time never ask for their outlines.
const SETTLE_MILLISECONDS = 100;

/**
 * Loads the mask outlines of the picture of a row while they are wanted, reloading when it is inferred anew.
 */
export function useMaskOutlines(
  cache: MaskOutlineCache,
  row: TableRow | null,
  isWanted: boolean,
): MaskOutlines | null {
  const picture =
    !isWanted || row === null || row.pictureFindings.length === 0
      ? null
      : { path: row.path, frame: row.frame, findings: row.pictureFindings };
  const key = picture === null ? null : outlineKeyOf(picture);
  return useAsyncResource<MaskOutlines>(
    key,
    () => (picture === null ? Promise.resolve<MaskOutlines>(new Map()) : cache.outlinesOf(picture)),
    {
      isStaleShown: false,
      debounceMilliseconds: key !== null && cache.has(key) ? 0 : SETTLE_MILLISECONDS,
    },
  );
}
