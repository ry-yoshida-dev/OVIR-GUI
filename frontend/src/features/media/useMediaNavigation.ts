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
  const requestedPath = useRef<string | null>(null);
  const openRequestCount = useRef(0);
  useEffect(() => {
    if (currentPath === requestedPath.current || openRequestCount.current === 0) requestedPath.current = null;
  }, [currentPath]);
  const showMedia = useCallback(
    (path: string) => {
      clearSelection();
      requestedPath.current = path;
      openRequestCount.current += 1;
      void show(path, null).then((isShown) => {
        openRequestCount.current -= 1;
        if (!isShown && requestedPath.current === path) requestedPath.current = null;
      });
    },
    [clearSelection, show],
  );
  const navigate = useCallback(
    (step: number) => {
      const requestedIndex = orderedMedia.findIndex((entry) => entry.path === requestedPath.current);
      const startIndex = requestedIndex < 0 ? currentMediaIndex : requestedIndex;
      const next = orderedMedia[clamp(startIndex + step, 0, orderedMedia.length - 1)];
      if (next !== undefined && next !== orderedMedia[startIndex]) showMedia(next.path);
    },
    [orderedMedia, currentMediaIndex, showMedia],
  );
  return { orderedMedia, currentMediaIndex, showMedia, navigate };
}
