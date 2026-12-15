export interface ViewportPosition {
  left: number;
  top: number;
}

export interface ViewportMargins {
  near: number;
  far: number;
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
