import { type ReactElement, type MouseEvent, useEffect, useEffectEvent, useState } from "react";
import type { MediaEntry, PictureKey } from "@/api/types";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import { scrollTopShowing } from "@/domain/visibleRows";
import { MediaListRow } from "./MediaListRow";

interface MediaGroupRowsProps {
  readonly entries: readonly MediaEntry[];
  // Element scrolling the list, so that only the files in view are drawn.
  readonly scroller: HTMLElement | null;
  readonly currentPath: string | null;
  readonly backgroundKey: PictureKey | null;
  readonly checkedPaths: ReadonlySet<string>;
  readonly onSelect: (path: string) => void;
  readonly onCheck: (path: string, isChecked: boolean) => void;
  readonly onOpenMenu: (event: MouseEvent, path: string) => void;
}

const ROW_HEIGHT = 25;
const OVERSCAN = 20;

/**
 * Files of one group of the media list. A folder can hold thousands of files, so only those in view are drawn, and the
 * current file is scrolled into view when it changes or its group unfolds.
 */
export function MediaGroupRows({
  entries,
  scroller,
  currentPath,
  backgroundKey,
  checkedPaths,
  onSelect,
  onCheck,
  onOpenMenu,
}: MediaGroupRowsProps): ReactElement {
  const [rows, setRows] = useState<HTMLDivElement | null>(null);
  const { first, last } = useVisibleRows(scroller, rows, ROW_HEIGHT, entries.length, OVERSCAN);

  // The row may not be drawn yet, so it is placed by its index; the sticky group heading is the scroll padding.
  const revealCurrent = useEffectEvent((list: HTMLElement, element: HTMLElement) => {
    const index = entries.findIndex((entry) => entry.path === currentPath);
    if (index < 0) return;
    const rowsTop = element.getBoundingClientRect().top - list.getBoundingClientRect().top + list.scrollTop;
    const row = { top: rowsTop + index * ROW_HEIGHT, height: ROW_HEIGHT };
    const headerHeight = Number.parseFloat(getComputedStyle(list).scrollPaddingTop) || 0;
    const top = scrollTopShowing(row, headerHeight, list);
    if (top !== list.scrollTop) list.scrollTop = top;
  });

  useEffect(() => {
    if (scroller !== null && rows !== null) revealCurrent(scroller, rows);
  }, [currentPath, scroller, rows]);

  return (
    <div
      ref={setRows}
      style={{ paddingTop: first * ROW_HEIGHT, paddingBottom: (entries.length - last) * ROW_HEIGHT }}
    >
      {entries.slice(first, last).map((entry) => (
        <MediaListRow
          key={entry.path}
          entry={entry}
          height={ROW_HEIGHT}
          isCurrent={entry.path === currentPath}
          isChecked={checkedPaths.has(entry.path)}
          isInferring={backgroundKey?.path === entry.path}
          onSelect={onSelect}
          onCheck={onCheck}
          onOpenMenu={onOpenMenu}
        />
      ))}
    </div>
  );
}
