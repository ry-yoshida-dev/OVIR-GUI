import { createContext } from "react";

/**
 * Places in the header of the center pane where the gallery shows its picture count and its sort button, so that
 * they take no row of their own. Null until the header has drawn them.
 */
export interface GalleryHeaderSlots {
  /** After the gallery and image toggle. */
  readonly count: HTMLElement | null;
  /** Before the view settings. */
  readonly sort: HTMLElement | null;
}

export const GalleryHeaderSlotsContext = createContext<GalleryHeaderSlots>({ count: null, sort: null });
