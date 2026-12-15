import { useCallback, useMemo, useState } from "react";
import type { MediaEntry } from "@/api/types";
import type { DisplayOptions } from "@/domain/displayOptions";
import { type ClassColors, classColorOf } from "@/domain/frameView";
import {
  buildGalleryGroups,
  GALLERY_SORT_OPTIONS,
  type GalleryGroup,
  type GallerySortValue,
  type GalleryTile,
} from "@/domain/galleryGroups";
import { positionOf } from "@/domain/galleryNavigation";
import type { TableRow } from "@/domain/resultTable";
import { GalleryInspector } from "./GalleryInspector";
import { GalleryShell } from "./GalleryShell";
import { GalleryTileView } from "./GalleryTileView";
import { panelSourceOf, tileSourceOf } from "./pictureSource";

interface ClassificationGalleryProps {
  readonly rows: readonly TableRow[];
  readonly media: readonly MediaEntry[];
  readonly currentPictureKey: string | null;
  readonly selectedKey: string | null;
  readonly classColors: ClassColors;
  readonly options: DisplayOptions;
  readonly onSelectRow: (row: TableRow) => void;
  readonly onOpenPicture: (path: string, frame: number | null) => void;
  readonly onSetAccepted: (rows: readonly TableRow[], isAccepted: boolean) => void;
}

function averageConfidenceOf(group: GalleryGroup): number | null {
  const confidences = group.tiles.flatMap((tile) => (tile.finding === null ? [] : [tile.finding.confidence]));
  if (confidences.length === 0) return null;
  return confidences.reduce((total, value) => total + value, 0) / confidences.length;
}

/**
 * Gallery of classified pictures under the classes they were given.
 */
export function ClassificationGallery({
  rows,
  media,
  currentPictureKey,
  selectedKey,
  classColors,
  options,
  onSelectRow,
  onOpenPicture,
  onSetAccepted,
}: ClassificationGalleryProps) {
  const [sort, setSort] = useState<GallerySortValue>("uncertain");
  const shownRows: readonly TableRow[] = useMemo(
    () => (options.isRejectedShown ? rows : rows.filter((row) => row.kind !== "finding" || row.finding.is_accepted)),
    [rows, options.isRejectedShown],
  );
  const groups: GalleryGroup[] = useMemo(
    () => buildGalleryGroups(shownRows, classColors, sort),
    [shownRows, classColors, sort],
  );
  const videoPaths: Set<string> = useMemo(
    () => new Set(media.filter((entry) => entry.kind === "video").map((entry) => entry.path)),
    [media],
  );
  const selectedPosition = useMemo(() => positionOf(groups, selectedKey), [groups, selectedKey]);
  const selectedTile: GalleryTile | null =
    selectedPosition === null ? null : (groups[selectedPosition.groupIndex]?.tiles[selectedPosition.tileIndex] ?? null);
  const tileCount: number = groups.reduce((total, group) => total + group.tiles.length, 0);

  const selectedTileKey = selectedTile?.row.key ?? null;
  const colorOf = useCallback((className: string): string => classColorOf(classColors, className), [classColors]);

  if (rows.length === 0) {
    return (
      <div className="classification-gallery">
        <div className="gallery-empty">Pictures appear here after they are classified.</div>
      </div>
    );
  }

  return (
    <GalleryShell
      className="classification-gallery"
      groups={groups}
      pictureCount={tileCount}
      sortOptions={GALLERY_SORT_OPTIONS}
      sort={sort}
      onSortChange={setSort}
      averageConfidenceOf={options.isConfidenceShown ? averageConfidenceOf : null}
      selectedPosition={selectedPosition}
      selectedTileKey={selectedTileKey}
      onSelectTile={(tile) => onSelectRow(tile.row)}
      onOpenTile={(tile) => onOpenPicture(tile.row.path, tile.row.frame)}
      onToggleAccepted={(tile) => {
        if (tile.finding !== null) onSetAccepted([tile.row], !tile.finding.is_accepted);
      }}
      renderTile={(tile, group) => (
        <GalleryTileView
          key={tile.row.key}
          tile={tile}
          color={group.color}
          imageSource={tileSourceOf(tile.row, videoPaths)}
          isSelected={tile.row.key === selectedTileKey}
          isCurrent={tile.pictureKey === currentPictureKey}
          isConfidenceShown={options.isConfidenceShown}
          colorOf={colorOf}
          onSelect={onSelectRow}
          onOpen={onOpenPicture}
        />
      )}
      inspector={
        <GalleryInspector
          tile={selectedTile}
          imageSource={selectedTile === null ? null : panelSourceOf(selectedTile.row, videoPaths)}
          colorOf={colorOf}
          onOpen={onOpenPicture}
          onSetAccepted={(tile, isAccepted) => onSetAccepted([tile.row], isAccepted)}
        />
      }
    />
  );
}
