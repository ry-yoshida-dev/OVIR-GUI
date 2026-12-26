import { type CSSProperties, type KeyboardEvent, type ReactNode, useCallback, useContext, useEffect, useEffectEvent, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { galleryLayoutOf } from "@/domain/galleryLayout";
import { directionOf, firstPosition, type GalleryPosition, moveInGallery, positionAfterRemoval } from "@/domain/galleryNavigation";
import { scrollTopShowing } from "@/domain/visibleRows";
import { useStoredState } from "@/behaviors/useStoredState";
import { useMenu } from "@/components/Menu";
import { Splitter } from "@/components/Splitter";
import { SortDirectionGlyph } from "@/components/glyphs/SortDirectionGlyph";
import {
  GALLERY_GROUPING_OPTIONS,
  type GalleryGrouping,
  type GallerySortOption,
  type GallerySortOrder,
} from "@/domain/galleryGroups";
import { isNumber } from "@/domain/guards";
import { clamp } from "@/domain/numbers";
import { countedNoun } from "@/domain/statisticsFormat";
import "./Gallery.css";
import { GallerySection, type GallerySectionGroup } from "./GallerySection";
import { GalleryHeaderSlotsContext } from "./galleryHeaderSlots";

interface InspectorLayout {
  readonly width: number;
}

const DEFAULT_INSPECTOR_LAYOUT: InspectorLayout = { width: 280 };
const INSPECTOR_MINIMUM_WIDTH = 240;
const INSPECTOR_MAXIMUM_WIDTH = 900;
// Width the tiles keep beside the widest panel.
const TILES_MINIMUM_WIDTH = 220;

interface GalleryShellProps<Tile, Group extends GallerySectionGroup<Tile>, Sort extends string> {
  readonly className: string;
  readonly groups: readonly (Group & GallerySectionGroup<Tile>)[];
  readonly pictureCount: number;
  readonly sortOptions: readonly GallerySortOption<Sort>[];
  readonly sort: GallerySortOrder<Sort>;
  readonly onSortChange: (sort: GallerySortOrder<Sort>) => void;
  readonly grouping: GalleryGrouping;
  readonly onGroupingChange: (grouping: GalleryGrouping) => void;
  // Null while confidences are hidden.
  readonly averageConfidenceOf: ((group: Group) => number | null) | null;
  readonly selectedPosition: GalleryPosition | null;
  readonly selectedTileKey: string | null;
  readonly onSelectTile: (tile: Tile) => void;
  readonly onOpenTile: (tile: Tile) => void;
  readonly onToggleAccepted: (tile: Tile) => void;
  readonly renderTile: (tile: Tile, group: Group) => ReactNode;
  readonly inspector: ReactNode;
}

/**
 * Frame shared by the galleries: the picture count and the grouping and sort buttons in the pane header, the groups of tiles with keyboard selection, and the panel beside them, whose width is dragged and remembered.
 */
export function GalleryShell<Tile, Group extends GallerySectionGroup<Tile>, Sort extends string>({
  className,
  groups,
  pictureCount,
  sortOptions,
  sort,
  onSortChange,
  grouping,
  onGroupingChange,
  averageConfidenceOf,
  selectedPosition,
  selectedTileKey,
  onSelectTile,
  onOpenTile,
  onToggleAccepted,
  renderTile,
  inspector,
}: GalleryShellProps<Tile, Group, Sort>): ReactNode {
  const [scroller, setScroller] = useState<HTMLElement | null>(null);
  const [body, setBody] = useState<HTMLElement | null>(null);
  const [bodyWidth, setBodyWidth] = useState<number | null>(null);
  const [inspectorLayout, setInspectorLayout] = useStoredState<InspectorLayout>(
    "ovir-gui.gallery-inspector",
    DEFAULT_INSPECTOR_LAYOUT,
    { width: isNumber },
  );
  const sortMenu = useMenu();
  const groupingMenu = useMenu();
  const groupingLabel = GALLERY_GROUPING_OPTIONS.find((option) => option.value === grouping)?.label ?? "";
  const headerSlots = useContext(GalleryHeaderSlotsContext);
  const sortLabel = sortOptions.find((option) => option.value === sort.value)?.label ?? "";
  const directionName = sort.isDescending ? "Descending" : "Ascending";
  const [gridWidth, setGridWidth] = useState<number | null>(null);
  const grids = useRef(new Map<string, HTMLElement>());
  const layout = gridWidth === null ? null : galleryLayoutOf(gridWidth);
  const tileAt = (position: GalleryPosition | null): Tile | undefined =>
    position === null ? undefined : groups[position.groupIndex]?.tiles[position.tileIndex];
  const selectedTile = tileAt(selectedPosition);
  const lastPosition = useRef<GalleryPosition | null>(null);
  useEffect(() => {
    if (selectedPosition !== null) lastPosition.current = selectedPosition;
  }, [selectedPosition]);

  useEffect(() => {
    if (scroller === null) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry !== undefined) setGridWidth(entry.contentRect.width);
    });
    observer.observe(scroller);
    return () => observer.disconnect();
  }, [scroller]);

  useEffect(() => {
    if (body === null) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry !== undefined) setBodyWidth(entry.contentRect.width);
    });
    observer.observe(body);
    return () => observer.disconnect();
  }, [body]);
  const inspectorMaximumWidth =
    bodyWidth === null
      ? INSPECTOR_MAXIMUM_WIDTH
      : clamp(bodyWidth - TILES_MINIMUM_WIDTH, INSPECTOR_MINIMUM_WIDTH, INSPECTOR_MAXIMUM_WIDTH);
  const inspectorWidth = clamp(inspectorLayout.width, INSPECTOR_MINIMUM_WIDTH, inspectorMaximumWidth);

  const registerGrid = useCallback((groupKey: string, grid: HTMLElement | null) => {
    if (grid === null) grids.current.delete(groupKey);
    else grids.current.set(groupKey, grid);
  }, []);

  const revealSelection = useEffectEvent((element: HTMLElement) => {
    if (selectedPosition === null || layout === null) return;
    const grid = grids.current.get(groups[selectedPosition.groupIndex]?.key ?? "");
    if (grid === undefined) return;
    const gridTop = grid.getBoundingClientRect().top - element.getBoundingClientRect().top + element.scrollTop;
    const row = Math.floor(selectedPosition.tileIndex / layout.columnCount);
    const headerHeight = grid.previousElementSibling?.clientHeight ?? 0;
    element.scrollTo({
      top: scrollTopShowing({ top: gridTop + row * layout.rowPitch, height: layout.tileHeight }, headerHeight, element),
    });
  });
  const isLaidOut = layout !== null;
  useEffect(() => {
    if (selectedTileKey !== null && isLaidOut && scroller !== null) revealSelection(scroller);
  }, [selectedTileKey, isLaidOut, scroller]);

  const handleKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const direction = directionOf(event.key);
    if (direction !== null) {
      event.preventDefault();
      const columnCounts = groups.map(() => layout?.columnCount ?? 1);
      const next = tileAt(
        selectedPosition === null
          ? lastPosition.current === null
            ? firstPosition(groups)
            : positionAfterRemoval(groups, lastPosition.current)
          : moveInGallery(groups, columnCounts, selectedPosition, direction),
      );
      if (next !== undefined && next !== selectedTile) onSelectTile(next);
    } else if (event.key === "Enter") {
      if (selectedTile === undefined) return;
      event.preventDefault();
      onOpenTile(selectedTile);
    } else if (event.key === " ") {
      event.preventDefault();
      if (selectedTile !== undefined) onToggleAccepted(selectedTile);
    }
  };

  return (
    <div className={className}>
      {headerSlots.count !== null &&
        createPortal(<span className="gallery-count">{countedNoun(pictureCount, "picture")}</span>, headerSlots.count)}
      {headerSlots.sort !== null &&
        createPortal(
          <>
            <button
              type="button"
              className="sheet-button"
              aria-haspopup="menu"
              aria-label={`Group pictures: ${groupingLabel}`}
              title="Show the pictures under the classes found on them, or each picture once"
              onClick={(event) =>
                groupingMenu.openBelowEnd(
                  event.currentTarget,
                  GALLERY_GROUPING_OPTIONS.map((option) => ({
                    label: option.label,
                    isChecked: option.value === grouping,
                    onSelect: () => onGroupingChange(option.value),
                  })),
                )
              }
            >
              <span className="gallery-sort-prefix">Group:</span>
              {groupingLabel}
            </button>
            {groupingMenu.element}
            <button
              type="button"
              className="sheet-button"
              aria-haspopup="menu"
              aria-label={`Sort pictures: ${sortLabel}, ${directionName.toLowerCase()}`}
              title="Order of the pictures"
              onClick={(event) =>
                sortMenu.openBelowEnd(event.currentTarget, [
                  ...sortOptions.map((option) => ({
                    label: option.label,
                    isChecked: option.value === sort.value,
                    onSelect: () => onSortChange({ ...sort, value: option.value }),
                  })),
                  { label: "", isSeparator: true },
                  ...[false, true].map((isDescending) => ({
                    label: (
                      <span className="gallery-sort-direction">
                        <SortDirectionGlyph isDescending={isDescending} />
                        {isDescending ? "Descending" : "Ascending"}
                      </span>
                    ),
                    isChecked: sort.isDescending === isDescending,
                    onSelect: () => onSortChange({ ...sort, isDescending }),
                  })),
                ])
              }
            >
              <span className="gallery-sort-prefix">Sort:</span>
              {sortLabel}
              <SortDirectionGlyph isDescending={sort.isDescending} />
            </button>
            {sortMenu.element}
          </>,
          headerSlots.sort,
        )}
      <div
        ref={setBody}
        className="gallery-body"
        style={{ "--gallery-inspector-width": `${inspectorWidth}px` } as CSSProperties}
      >
        <div ref={setScroller} className="gallery-scroll" tabIndex={0} onKeyDown={handleKeyDown}>
          {layout !== null &&
            groups.map((group) => (
              <GallerySection
                key={group.key}
                group={group}
                averageConfidence={averageConfidenceOf?.(group) ?? null}
                layout={layout}
                scroller={scroller}
                registerGrid={registerGrid}
                renderTile={(tile: Tile) => renderTile(tile, group)}
              />
            ))}
        </div>
        <Splitter
          label="Width of the picture details"
          size={inspectorWidth}
          minimum={INSPECTOR_MINIMUM_WIDTH}
          maximum={inspectorMaximumWidth}
          onResize={(delta) =>
            setInspectorLayout((current) => {
              const shown = clamp(current.width, INSPECTOR_MINIMUM_WIDTH, inspectorMaximumWidth);
              return { width: clamp(shown - delta, INSPECTOR_MINIMUM_WIDTH, inspectorMaximumWidth) };
            })
          }
        />
        {inspector}
      </div>
    </div>
  );
}
