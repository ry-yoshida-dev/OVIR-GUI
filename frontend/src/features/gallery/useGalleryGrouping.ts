import { useStoredState } from "@/behaviors/useStoredState";
import type { GalleryGrouping } from "@/domain/galleryGroups";

interface StoredGrouping {
  readonly grouping: GalleryGrouping;
}

const DEFAULT_GROUPING: StoredGrouping = { grouping: "class" };

const isGrouping = (value: unknown): value is GalleryGrouping => value === "class" || value === "none";

/**
 * Whether the galleries group their pictures by class, shared by every task and remembered across sessions.
 */
export function useGalleryGrouping(): readonly [GalleryGrouping, (grouping: GalleryGrouping) => void] {
  const [stored, setStored] = useStoredState<StoredGrouping>("ovir-gui.gallery-grouping", DEFAULT_GROUPING, {
    grouping: isGrouping,
  });
  return [stored.grouping, (grouping) => setStored({ grouping })];
}
