/** Sizes of the binder of task tabs, in pixels. */
export const BINDER_GEOMETRY = {
  tabWidth: 184,
  tabGap: 2,
  /** Height of the band the tabs stand in, above the sheet. */
  bandHeight: 40,
  /** How far the tabs behind the chosen one sit lower than it. */
  backTabDrop: 7,
  sheetCornerRadius: 0,
  tabCornerRadius: 11,
  /** Radius of the concave curve joining a tab's side to the sheet. */
  filletRadius: 10,
} as const;

/** Left edge of the tab at this position. */
export function tabXOf(index: number): number {
  return index * (BINDER_GEOMETRY.tabWidth + BINDER_GEOMETRY.tabGap);
}

/** Width of this many tabs side by side. */
export function tabsWidthOf(count: number): number {
  return count * BINDER_GEOMETRY.tabWidth + Math.max(0, count - 1) * BINDER_GEOMETRY.tabGap;
}

// A tab this close to the sheet's left edge runs straight down into it, without a fillet on its left.
function isTabAtSheetEdge(tabX: number): boolean {
  return tabX < BINDER_GEOMETRY.filletRadius + BINDER_GEOMETRY.sheetCornerRadius;
}

/** SVG path of the chosen tab, joined to the sheet by fillets. */
export function tabPath(tabX: number): string {
  const { tabWidth, bandHeight, tabCornerRadius: corner, filletRadius: fillet } = BINDER_GEOMETRY;
  const left = tabX;
  const right = tabX + tabWidth;
  const base = bandHeight + 1;
  const parts: string[] = isTabAtSheetEdge(tabX)
    ? [`M0 ${base}`, `L0 ${corner}`, `A${corner} ${corner} 0 0 1 ${corner} 0`]
    : [
        `M${left - fillet} ${base}`,
        `L${left - fillet} ${bandHeight}`,
        `A${fillet} ${fillet} 0 0 0 ${left} ${bandHeight - fillet}`,
        `L${left} ${corner}`,
        `A${corner} ${corner} 0 0 1 ${left + corner} 0`,
      ];
  parts.push(
    `L${right - corner} 0`,
    `A${corner} ${corner} 0 0 1 ${right} ${corner}`,
    `L${right} ${bandHeight - fillet}`,
    `A${fillet} ${fillet} 0 0 0 ${right + fillet} ${bandHeight}`,
    `L${right + fillet} ${base}`,
    "Z",
  );
  return parts.join(" ");
}

/** SVG path of a tab behind the chosen one, its left edge at x. */
export function backPath(x: number): string {
  const { tabWidth, bandHeight, tabCornerRadius: corner, backTabDrop } = BINDER_GEOMETRY;
  const top = backTabDrop;
  const bottom = bandHeight + 12;
  return `M${x} ${bottom} L${x} ${top + corner} A${corner} ${corner} 0 0 1 ${x + corner} ${top} L${x + tabWidth - corner} ${top} A${corner} ${corner} 0 0 1 ${x + tabWidth} ${top + corner} L${x + tabWidth} ${bottom} Z`;
}
