import { type RefObject, useEffectEvent, useLayoutEffect, useRef, useState } from "react";
import { type PaneSide, type PanelSize, placeBesidePane, roomBesidePane } from "@/domain/panelPlacement";
import type { ViewportPosition } from "@/domain/viewportPlacement";

export interface PanelBesideOptions<Panel extends HTMLElement> {
  /**
   * Size to give the panel, from the panel and the width of the window beside the pane; `null` waits for the next
   * placement. Without it the panel keeps the size it has.
   */
  readonly sizeOf?: (panel: Panel, room: number) => PanelSize | null;
  /** Width the panel has before it is first placed, e.g. to measure its content at full size. */
  readonly initialWidth?: number;
  /** Whether the panel is placed again whenever the window is resized. */
  readonly isFollowingResize?: boolean;
}

export interface PanelPlacement extends ViewportPosition {
  /** Width given by `sizeOf`; absent when the panel keeps its own width. */
  readonly width?: number;
}

export interface PanelBeside<Panel extends HTMLElement> {
  readonly panel: RefObject<Panel | null>;
  readonly position: PanelPlacement;
  /** Whether the panel has been placed; before that it sits at the top-left corner. */
  readonly isPlaced: boolean;
}

/**
 * Places a panel beside the pane holding its anchor (the nearest `.pane` around it, or the anchor itself), once it is
 * measured, kept inside the window.
 */
export function usePanelBeside<Panel extends HTMLElement>(
  anchor: RefObject<HTMLElement | null>,
  side: PaneSide,
  { sizeOf, initialWidth, isFollowingResize = false }: PanelBesideOptions<Panel> = {},
): PanelBeside<Panel> {
  const panel = useRef<Panel>(null);
  const [position, setPosition] = useState<PanelPlacement>(
    initialWidth === undefined ? { left: 0, top: 0 } : { left: 0, top: 0, width: initialWidth },
  );
  const [isPlaced, setIsPlaced] = useState(false);

  const place = useEffectEvent(() => {
    const field = anchor.current;
    const element = panel.current;
    if (field === null || element === null) return;
    const pane = (field.closest(".pane") ?? field).getBoundingClientRect();
    const size = sizeOf === undefined ? element.getBoundingClientRect() : sizeOf(element, roomBesidePane(side, pane, window.innerWidth));
    if (size === null) return;
    const placed = placeBesidePane(side, field.getBoundingClientRect(), pane, size);
    setPosition(sizeOf === undefined ? placed : { ...placed, width: size.width });
    setIsPlaced(true);
  });

  useLayoutEffect(() => {
    place();
    if (!isFollowingResize) return;
    const onResize = () => place();
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, [anchor, isFollowingResize]);

  return { panel, position, isPlaced };
}
