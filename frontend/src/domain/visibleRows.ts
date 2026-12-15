/**
 * Part of a scrolled content in view, measured from the top of the content.
 */
export interface ScrollWindow {
  readonly top: number;
  readonly height: number;
}

export interface RowRange {
  readonly first: number;
  readonly last: number;
}

/**
 * Rows to draw of a list whose rows all have the same height: the ones in view and some beyond both edges. The last
 * row is exclusive.
 */
export function visibleRowsOf(
  { top, height }: ScrollWindow,
  rowHeight: number,
  rowCount: number,
  overscan: number,
): RowRange {
  const last = Math.min(rowCount, Math.max(0, Math.ceil((top + height) / rowHeight) + overscan));
  return { first: Math.min(last, Math.max(0, Math.floor(top / rowHeight) - overscan)), last };
}

/**
 * Scroll position closest to the current one at which a row is fully in view below a header that stays at the top.
 *
 * @param row Place of the row in the scrolled content, which includes the header.
 */
export function scrollTopShowing(
  { top, height }: ScrollWindow,
  headerHeight: number,
  { scrollTop, clientHeight }: Pick<Element, "scrollTop" | "clientHeight">,
): number {
  if (top - headerHeight < scrollTop) return top - headerHeight;
  return Math.max(scrollTop, top + height - clientHeight);
}
