import { type ReactNode, useCallback, useState } from "react";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import { type GalleryLayout, galleryGridHeightOf, galleryRowCountOf } from "@/domain/galleryLayout";

export interface GallerySectionGroup<Tile> {
  readonly key: string;
  readonly title: string;
  readonly color: string | null;
  readonly isStatus: boolean;
  readonly tiles: readonly Tile[];
}

interface GallerySectionProps<Tile> {
  readonly group: GallerySectionGroup<Tile>;
  readonly averageConfidence: number | null;
  readonly layout: GalleryLayout;
  readonly scroller: HTMLElement | null;
  readonly registerGrid: (groupKey: string, grid: HTMLElement | null) => void;
  readonly renderTile: (tile: Tile) => ReactNode;
}

const OVERSCAN_ROWS = 3;

/**
 * One group of a gallery under its heading, drawing only the rows of tiles near the part in view.
 */
export function GallerySection<Tile>({
  group,
  averageConfidence,
  layout,
  scroller,
  registerGrid,
  renderTile,
}: GallerySectionProps<Tile>): ReactNode {
  const [grid, setGrid] = useState<HTMLElement | null>(null);
  const mountGrid = useCallback(
    (element: HTMLElement | null) => {
      setGrid(element);
      registerGrid(group.key, element);
    },
    [group.key, registerGrid],
  );
  const rowCount = galleryRowCountOf(group.tiles.length, layout);
  const { first, last } = useVisibleRows(scroller, grid, layout.rowPitch, rowCount, OVERSCAN_ROWS);
  return (
    <section className={group.isStatus ? "gallery-group status" : "gallery-group"}>
      <header className="gallery-group-header">
        {group.color !== null && <span className="gallery-dot" style={{ background: group.color }} />}
        <span className="gallery-group-title">{group.title}</span>
        <span className="gallery-group-count">{group.tiles.length}</span>
        {averageConfidence !== null && (
          <span className="gallery-group-average">avg {averageConfidence.toFixed(3)}</span>
        )}
      </header>
      <div
        className="gallery-grid"
        ref={mountGrid}
        style={{ height: galleryGridHeightOf(rowCount, layout), paddingTop: first * layout.rowPitch }}
      >
        {group.tiles.slice(first * layout.columnCount, last * layout.columnCount).map(renderTile)}
      </div>
    </section>
  );
}
