import { placeInViewport, type ViewportMargins, type ViewportPosition } from "@/domain/viewportPlacement";

/**
 * Side of its pane a panel opens on: right of the setup pane, aligned with the header of the field that opened it, or
 * left of the results pane, centred on the control that opened it.
 */
export type PaneSide = "right" | "left";

export interface PlacementBounds {
  readonly left: number;
  readonly right: number;
  readonly top: number;
  readonly height: number;
}

export interface PanelSize {
  readonly width: number;
  readonly height: number;
}

/** Margins a panel beside a pane keeps from the edges of the window. */
export const PANEL_BESIDE_MARGINS: Readonly<ViewportMargins> = { near: 8, far: 8 };
const RIGHT_GAP = 10;
const LEFT_GAP = 12;
/** How far above its field a panel on the right starts, so that its header lines up with the field's section. */
const HEADER_OFFSET = 40;

/** Left edge of a panel on the right of the pane. */
function rightLeftOf(pane: PlacementBounds): number {
  return pane.right + RIGHT_GAP;
}

/**
 * Width of the window beside the pane on the given side, which a panel can take without covering the pane.
 */
export function roomBesidePane(side: PaneSide, pane: PlacementBounds, windowWidth: number): number {
  switch (side) {
    case "right":
      return windowWidth - rightLeftOf(pane) - PANEL_BESIDE_MARGINS.far;
    case "left":
      return pane.left - LEFT_GAP - PANEL_BESIDE_MARGINS.near;
    default: {
      const unknown: never = side;
      throw new TypeError(`Unknown pane side: ${String(unknown)}`);
    }
  }
}

/**
 * Places a panel of the given size beside the pane holding its anchor on the given side, kept inside the window.
 */
export function placeBesidePane(
  side: PaneSide,
  anchor: PlacementBounds,
  pane: PlacementBounds,
  size: PanelSize,
): ViewportPosition {
  switch (side) {
    case "right":
      return placeInViewport({ left: rightLeftOf(pane), top: anchor.top - HEADER_OFFSET }, size, PANEL_BESIDE_MARGINS);
    case "left":
      return placeInViewport(
        { left: pane.left - LEFT_GAP - size.width, top: anchor.top + anchor.height / 2 - size.height / 2 },
        size,
        PANEL_BESIDE_MARGINS,
      );
    default: {
      const unknown: never = side;
      throw new TypeError(`Unknown pane side: ${String(unknown)}`);
    }
  }
}
