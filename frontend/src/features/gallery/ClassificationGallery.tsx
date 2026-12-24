import { type ReactNode, useCallback, useMemo, useState } from "react";
import type { MediaEntry } from "@/api/types";
import type { DisplayOptions } from "@/domain/displayOptions";
import { type ClassColors, classColorOf } from "@/domain/frameView";
import {
  buildGalleryGroups,
  GALLERY_SORT_OPTIONS,
  type GalleryGroup,
  type GallerySortOrder,
  type GallerySortValue,
  type GalleryTile,
} from "@/domain/galleryGroups";
import { positionOf } from "@/domain/galleryNavigation";
import { averageConfidence, tileAt } from "@/domain/galleryTiles";
import type { TableRow } from "@/domain/resultTable";
import { GalleryEmpty } from "./GalleryEmpty";
import { GalleryInspector } from "./GalleryInspector";
import { GalleryShell } from "./GalleryShell";
import { GalleryTileView } from "./GalleryTileView";
import { panelSourceOf, tileSourceOf } from "./pictureSource";
import { useGalleryGrouping } from "./useGalleryGrouping";
import { useGalleryRows } from "./useGalleryRows";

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
  return averageConfidence(group.tiles.flatMap((tile) => (tile.finding === null ? [] : [tile.finding.confidence])));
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
}: ClassificationGalleryProps): ReactNode {
  const [grouping, setGrouping] = useGalleryGrouping();
  const [sort, setSort] = useState<GallerySortOrder<GallerySortValue>>({ value: "uncertain", isDescending: false });
  const { shownRows, mediaByPath } = useGalleryRows(rows, options.isRejectedShown, media);
  const groups: GalleryGroup[] = useMemo(
    () => buildGalleryGroups(shownRows, classColors, sort.value, sort.isDescending, grouping),
    [shownRows, classColors, sort, grouping],
  );
  const selectedPosition = useMemo(() => positionOf(groups, selectedKey), [groups, selectedKey]);
  const selectedTile: GalleryTile | null = tileAt(groups, selectedPosition);
  const tileCount: number = groups.reduce((total, group) => total + group.tiles.length, 0);

  const selectedTileKey = selectedTile?.row.key ?? null;
  const colorOf = useCallback((className: string): string => classColorOf(classColors, className), [classColors]);

  if (rows.length === 0) {
    return <GalleryEmpty className="classification-gallery" text="Pictures appear here after they are classified." />;
  }

  return (
    <GalleryShell
      className="classification-gallery"
      groups={groups}
      pictureCount={tileCount}
      sortOptions={GALLERY_SORT_OPTIONS}
      sort={sort}
      onSortChange={setSort}
      grouping={grouping}
      onGroupingChange={setGrouping}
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
          imageSource={tileSourceOf(tile.row, mediaByPath)}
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
          imageSource={selectedTile === null ? null : panelSourceOf(selectedTile.row, mediaByPath)}
          colorOf={colorOf}
          onOpen={onOpenPicture}
          onSetAccepted={(tile, isAccepted) => onSetAccepted([tile.row], isAccepted)}
        />
      }
    />
  );
}
