export interface ViewportPosition {
  readonly left: number;
  readonly top: number;
}

export interface ViewportMargins {
  readonly near: number;
  readonly far: number;
}

const ANCHOR_GAP = 6;

/**
 * Places a floating element centered below its anchor, or above it when there is only room above.
 */
export function placeAtAnchor(
  anchor: { left: number; top: number; bottom: number; width: number },
  size: { width: number; height: number },
  margin: number,
): ViewportPosition {
  const below = anchor.bottom + ANCHOR_GAP;
  const above = anchor.top - ANCHOR_GAP - size.height;
  const isFittingBelow = below + size.height <= window.innerHeight - margin;
  return placeInViewport(
    {
      left: anchor.left + anchor.width / 2 - size.width / 2,
      top: isFittingBelow || above < margin ? below : above,
    },
    size,
    { near: margin, far: margin },
  );
}

/**
 * Moves a floating element of the given size so that it stays inside the window, keeping the near margin from the
 * top-left edges and the far margin from the bottom-right edges; the near margin wins on a small window.
 */
export function placeInViewport(
  desired: ViewportPosition,
  size: { width: number; height: number },
  margins: ViewportMargins,
): ViewportPosition {
  return {
    left: Math.max(
      margins.near,
      Math.min(desired.left, window.innerWidth - size.width - margins.far),
    ),
    top: Math.max(
      margins.near,
      Math.min(desired.top, window.innerHeight - size.height - margins.far),
    ),
  };
}

export interface BubblePlacement {
  readonly left: number;
  readonly top: number;
  /** Distance of the tip of the arrow from the left edge of the bubble. */
  readonly arrowLeft: number;
  /** Whether the bubble sits above its anchor, pointing down at it. */
  readonly isAbove: boolean;
}

const BUBBLE_GAP = 10;
const ARROW_INSET = 14;

/**
 * Places a speech bubble above its anchor, or below it when there is no room above, starting at the left edge of the
 * anchor and moved inside the viewport, with its arrow pointing at the middle of the anchor.
 */
export function placeBubble(
  anchor: { left: number; top: number; bottom: number; width: number },
  size: { width: number; height: number },
  viewport: { width: number; height: number },
  margin: number,
): BubblePlacement {
  const above = anchor.top - BUBBLE_GAP - size.height;
  const isAbove = above >= margin;
  const left = Math.max(margin, Math.min(anchor.left, viewport.width - size.width - margin));
  const middle = anchor.left + anchor.width / 2 - left;
  return {
    left,
    top: isAbove ? above : anchor.bottom + BUBBLE_GAP,
    arrowLeft: Math.max(ARROW_INSET, Math.min(middle, size.width - ARROW_INSET)),
    isAbove,
  };
}
