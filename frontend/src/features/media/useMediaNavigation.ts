import { useCallback, useEffect, useMemo, useRef } from "react";
import type { MediaEntry } from "@/api/types";
import { orderMedia } from "@/domain/mediaGroups";
import { clamp } from "@/domain/numbers";

export interface MediaNavigator {
  readonly orderedMedia: readonly MediaEntry[];
  readonly currentMediaIndex: number;
  readonly showMedia: (path: string) => void;
  readonly navigate: (step: number) => void;
}

/**
 * Steps through the open media in the order they are listed, images first, clearing the row selection on the way. Steps
 * taken before the server shows the file asked for last go on from that file.
 */
export function useMediaNavigation(
  media: readonly MediaEntry[] | undefined,
  currentPath: string | null,
  show: (path: string, frame: number | null) => Promise<boolean>,
  clearSelection: () => void,
): MediaNavigator {
  const orderedMedia = useMemo(() => orderMedia(media ?? []), [media]);
  const currentMediaIndex = orderedMedia.findIndex(
    (entry) => entry.path === currentPath,
  );
  // Files asked for and not shown yet, in order; the server may have answered before the state shows them.
  const requestedPaths = useRef<readonly string[]>([]);
  useEffect(() => {
    const shownIndex = currentPath === null ? -1 : requestedPaths.current.indexOf(currentPath);
    requestedPaths.current = shownIndex < 0 ? [] : requestedPaths.current.slice(shownIndex + 1);
  }, [currentPath]);
  const showMedia = useCallback(
    (path: string) => {
      clearSelection();
      requestedPaths.current = [...requestedPaths.current, path];
      void show(path, null).then((isShown) => {
        if (!isShown) requestedPaths.current = requestedPaths.current.filter((requested) => requested !== path);
      });
    },
    [clearSelection, show],
  );
  const navigate = useCallback(
    (step: number) => {
      const requestedIndex = orderedMedia.findIndex((entry) => entry.path === requestedPaths.current.at(-1));
      const startIndex = requestedIndex < 0 ? currentMediaIndex : requestedIndex;
      const next = orderedMedia[clamp(startIndex + step, 0, orderedMedia.length - 1)];
      if (next !== undefined && next !== orderedMedia[startIndex]) showMedia(next.path);
    },
    [orderedMedia, currentMediaIndex, showMedia],
  );
  return { orderedMedia, currentMediaIndex, showMedia, navigate };
}
