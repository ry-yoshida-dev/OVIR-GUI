import { useMemo, useState } from "react";
import { api } from "@/api/client";
import type { MediaEntry } from "@/api/types";
import type { DisplayOptions } from "@/domain/displayOptions";
import type { ClassColors } from "@/domain/frameView";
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
import { GalleryShell } from "./GalleryShell";
import { panelSourceOf, tileSourceOf } from "./pictureSource";
import { PictureGalleryInspector } from "./PictureGalleryInspector";
import { PictureTileView } from "./PictureTileView";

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
  const confidences = group.tiles.flatMap((tile) => tile.groupRows.map((row) => row.finding.confidence));
  if (confidences.length === 0) return null;
  return confidences.reduce((total, value) => total + value, 0) / confidences.length;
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
}: PictureGalleryProps) {
  const [sort, setSort] = useState<PictureGallerySortValue>("uncertain");
  const [outlineCache] = useState(() => new MaskOutlineCache(api.frame));
  const isMaskTask = taskView.findingShape === "mask";
  const shownRows: readonly TableRow[] = useMemo(
    () => (options.isRejectedShown ? rows : rows.filter((row) => row.kind !== "finding" || row.finding.is_accepted)),
    [rows, options.isRejectedShown],
  );
  const groups: PictureGroup[] = useMemo(
    () => buildPictureGroups(shownRows, classColors, taskView.emptyPictureText, sort),
    [shownRows, classColors, taskView.emptyPictureText, sort],
  );
  const videoPaths: Set<string> = useMemo(
    () => new Set(media.filter((entry) => entry.kind === "video").map((entry) => entry.path)),
    [media],
  );
  const selectedPosition = useMemo(() => pictureTilePositionOf(groups, selectedKey), [groups, selectedKey]);
  const selectedTile: PictureTile | null =
    selectedPosition === null ? null : (groups[selectedPosition.groupIndex]?.tiles[selectedPosition.tileIndex] ?? null);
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
    return (
      <div className="picture-gallery">
        <div className="gallery-empty">Pictures appear here after they are recognized.</div>
      </div>
    );
  }

  return (
    <GalleryShell
      className="picture-gallery"
      groups={groups}
      pictureCount={pictureCount}
      sortOptions={PICTURE_GALLERY_SORT_OPTIONS}
      sort={sort}
      onSortChange={setSort}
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
            imageSource={tileSourceOf(tile.leadRow, videoPaths)}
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
          imageSource={selectedTile === null ? null : panelSourceOf(selectedTile.leadRow, videoPaths)}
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
