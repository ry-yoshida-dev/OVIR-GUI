import { useLayoutEffect, useState } from "react";
import { type RowRange, visibleRowsOf } from "@/domain/visibleRows";

const NO_ROWS: RowRange = { first: 0, last: 0 };

/**
 * Rows to draw of a long list whose rows all have the same height, following its scroll container. Elements are passed
 * instead of refs, so that mounting either one anew measures it.
 *
 * @param rows Element whose top edge is where the first row starts.
 * @param overscan Rows drawn beyond both edges of the part in view.
 */
export function useVisibleRows(
  scroller: HTMLElement | null,
  rows: HTMLElement | null,
  rowHeight: number,
  rowCount: number,
  overscan: number,
): RowRange {
  const [range, setRange] = useState(NO_ROWS);
  // Without dependencies, since any render may have moved the rows, e.g. by changing what lies above them.
  useLayoutEffect(() => {
    if (scroller === null || rows === null || rowHeight <= 0) return;
    const measure = () => {
      const top = scroller.getBoundingClientRect().top - rows.getBoundingClientRect().top;
      const next = visibleRowsOf({ top, height: scroller.clientHeight }, rowHeight, rowCount, overscan);
      setRange((previous) => (previous.first === next.first && previous.last === next.last ? previous : next));
    };
    measure();
    scroller.addEventListener("scroll", measure, { passive: true });
    const observer = new ResizeObserver(measure);
    observer.observe(scroller);
    return () => {
      scroller.removeEventListener("scroll", measure);
      observer.disconnect();
    };
  });
  return { first: Math.min(range.first, rowCount), last: Math.min(range.last, rowCount) };
}
