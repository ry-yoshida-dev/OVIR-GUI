import { type ReactNode, useMemo, useState } from "react";
import { api } from "@/api/client";
import type { MediaEntry } from "@/api/types";
import type { DisplayOptions } from "@/domain/displayOptions";
import type { ClassColors } from "@/domain/frameView";
import type { GallerySortOrder } from "@/domain/galleryGroups";
import { averageConfidence, tileAt } from "@/domain/galleryTiles";
import { MaskOutlineCache } from "@/domain/maskOutlineCache";
import {
  buildPictureGroups,
  PICTURE_GALLERY_SORT_OPTIONS,
  type PictureGallerySortValue,
  type PictureGroup,
  type PictureTile,
  pictureTilePositionOf,
} from "@/domain/pictureGallery";
import type { FindingRow, TableRow } from "@/domain/resultTable";
import type { TaskView } from "@/domain/taskViews";
import "./PictureGallery.css";
import { GalleryEmpty } from "./GalleryEmpty";
import { GalleryShell } from "./GalleryShell";
import { panelSourceOf, tileSourceOf } from "./pictureSource";
import { PictureGalleryInspector } from "./PictureGalleryInspector";
import { PictureTileView } from "./PictureTileView";
import { useGalleryGrouping } from "./useGalleryGrouping";
import { useGalleryRows } from "./useGalleryRows";

interface PictureGalleryProps {
  readonly taskView: TaskView;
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

function averageConfidenceOf(group: PictureGroup): number | null {
  return averageConfidence(group.tiles.flatMap((tile) => tile.groupRows.map((row) => row.finding.confidence)));
}

/**
 * Gallery of detected or segmented pictures with their boxes and masks drawn, grouped by the classes found on them.
 */
export function PictureGallery({
  taskView,
  rows,
  media,
  currentPictureKey,
  selectedKey,
  classColors,
  options,
  onSelectRow,
  onOpenPicture,
  onSetAccepted,
}: PictureGalleryProps): ReactNode {
  const [grouping, setGrouping] = useGalleryGrouping();
  const [sort, setSort] = useState<GallerySortOrder<PictureGallerySortValue>>({ value: "uncertain", isDescending: false });
  const [outlineCache] = useState(() => new MaskOutlineCache(api.frame));
  const isMaskTask = taskView.findingShape === "mask";
  const { shownRows, mediaByPath } = useGalleryRows(rows, options.isRejectedShown, media);
  const groups: PictureGroup[] = useMemo(
    () => buildPictureGroups(shownRows, classColors, taskView.emptyPictureText, sort.value, sort.isDescending, grouping),
    [shownRows, classColors, taskView.emptyPictureText, sort, grouping],
  );
  const selectedPosition = useMemo(() => pictureTilePositionOf(groups, selectedKey), [groups, selectedKey]);
  const selectedTile: PictureTile | null = tileAt(groups, selectedPosition);
  const selectedFinding: FindingRow | null =
    selectedTile === null
      ? null
      : (selectedTile.pictureRows.find((row) => row.key === selectedKey) ??
        (selectedTile.leadRow.kind === "finding" ? selectedTile.leadRow : null));
  const pictureCount = useMemo(
    () => new Set(groups.flatMap((group) => group.tiles.map((tile) => tile.pictureKey))).size,
    [groups],
  );
  const selectedTileKey = selectedTile?.key ?? null;

  if (rows.length === 0) {
    return <GalleryEmpty className="picture-gallery" text="Pictures appear here after they are recognized." />;
  }

  return (
    <GalleryShell
      className="picture-gallery"
      groups={groups}
      pictureCount={pictureCount}
      sortOptions={PICTURE_GALLERY_SORT_OPTIONS}
      sort={sort}
      onSortChange={setSort}
      grouping={grouping}
      onGroupingChange={setGrouping}
      averageConfidenceOf={options.isConfidenceShown ? averageConfidenceOf : null}
      selectedPosition={selectedPosition}
      selectedTileKey={selectedTileKey}
      onSelectTile={(tile) => onSelectRow(tile.leadRow)}
      onOpenTile={(tile) => onOpenPicture(tile.leadRow.path, tile.leadRow.frame)}
      onToggleAccepted={() => {
        if (selectedFinding !== null) onSetAccepted([selectedFinding], !selectedFinding.finding.is_accepted);
      }}
      renderTile={(tile) => {
        const isSelected = tile.key === selectedTileKey;
        return (
          <PictureTileView
            key={tile.key}
            tile={tile}
            imageSource={tileSourceOf(tile.leadRow, mediaByPath)}
            highlightedKey={isSelected ? (selectedFinding?.key ?? null) : null}
            isSelected={isSelected}
            isCurrent={tile.pictureKey === currentPictureKey}
            isMaskTask={isMaskTask}
            options={options}
            classColors={classColors}
            outlineCache={outlineCache}
            onSelect={onSelectRow}
            onOpen={onOpenPicture}
          />
        );
      }}
      inspector={
        <PictureGalleryInspector
          taskView={taskView}
          tile={selectedTile}
          selectedFinding={selectedFinding}
          imageSource={selectedTile === null ? null : panelSourceOf(selectedTile.leadRow, mediaByPath)}
          isMaskTask={isMaskTask}
          options={options}
          classColors={classColors}
          outlineCache={outlineCache}
          onSelectRow={onSelectRow}
          onOpen={onOpenPicture}
          onSetAccepted={(row, isAccepted) => onSetAccepted([row], isAccepted)}
        />
      }
    />
  );
}
