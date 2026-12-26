import { type ReactElement, type ReactNode, type RefObject, useEffect, useEffectEvent, useState } from "react";
import type { ClassEntry } from "@/api/types";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import { scrollTopShowing } from "@/domain/visibleRows";
import { CLASS_ROW_HEIGHT } from "./ClassRow";

interface CollapsedClassRowsProps {
  /** Element scrolling the tree, so that only the classes in view are drawn. */
  readonly scroller: HTMLElement | null;
  readonly classes: readonly ClassEntry[];
  readonly first: number;
  readonly count: number;
  readonly selectedIndex: number | null;
  /** Counts the rows selected so far; only a new one is scrolled to, not the same one drawn anew. */
  readonly selectionSerial: number;
  readonly revealedSerial: Readonly<RefObject<number>>;
  readonly renderRow: (entry: ClassEntry, classIndex: number) => ReactNode;
}

const OVERSCAN = 20;

/**
 * Collapsed classes following each other in the tree. A class list can hold thousands of them, so only those in view are
 * drawn, and one that was just selected is scrolled into view.
 */
export function CollapsedClassRows({
  scroller,
  classes,
  first,
  count,
  selectedIndex,
  selectionSerial,
  revealedSerial,
  renderRow,
}: CollapsedClassRowsProps): ReactElement {
  const [rows, setRows] = useState<HTMLDivElement | null>(null);
  const visible = useVisibleRows(scroller, rows, CLASS_ROW_HEIGHT, count, OVERSCAN);

  // The row may not be drawn yet, so it is placed by its index.
  const revealSelected = useEffectEvent((list: HTMLElement, element: HTMLElement) => {
    if (revealedSerial.current === selectionSerial) return;
    if (selectedIndex === null || selectedIndex < first || selectedIndex >= first + count) return;
    const rowsTop = element.getBoundingClientRect().top - list.getBoundingClientRect().top + list.scrollTop;
    const row = { top: rowsTop + (selectedIndex - first) * CLASS_ROW_HEIGHT, height: CLASS_ROW_HEIGHT };
    const top = scrollTopShowing(row, 0, list);
    if (top !== list.scrollTop) list.scrollTop = top;
  });
  useEffect(() => {
    if (scroller !== null && rows !== null) revealSelected(scroller, rows);
  }, [selectionSerial, scroller, rows]);

  return (
    <div
      ref={setRows}
      className="collapsed-classes"
      style={{ paddingTop: visible.first * CLASS_ROW_HEIGHT, paddingBottom: (count - visible.last) * CLASS_ROW_HEIGHT }}
    >
      {classes
        .slice(first + visible.first, first + visible.last)
        .map((entry, index) => renderRow(entry, first + visible.first + index))}
    </div>
  );
}
