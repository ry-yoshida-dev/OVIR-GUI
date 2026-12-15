import { useMemo } from "react";
import type { DisplayOptions } from "@/domain/displayOptions";
import { type ClassColors, classColorOf } from "@/domain/frameView";
import type { MaskOutlineCache } from "@/domain/maskOutlineCache";
import type { PictureTile } from "@/domain/pictureGallery";
import { type FindingRow, frameText, type TableRow } from "@/domain/resultTable";
import { FindingOverlay } from "./FindingOverlay";
import { useMaskOutlines } from "./useMaskOutlines";

interface PictureTileViewProps {
  readonly tile: PictureTile;
  readonly imageSource: string;
  readonly highlightedKey: string | null;
  readonly isSelected: boolean;
  readonly isCurrent: boolean;
  readonly isMaskTask: boolean;
  readonly options: DisplayOptions;
  readonly classColors: ClassColors;
  readonly outlineCache: MaskOutlineCache;
  readonly onSelect: (row: TableRow) => void;
  readonly onOpen: (path: string, frame: number | null) => void;
}

interface ClassCount {
  className: string;
  count: number;
}

function classCountsOf(rows: readonly FindingRow[], classColors: ClassColors): ClassCount[] {
  const counts = new Map<string, number>();
  for (const row of rows) {
    if (!row.finding.is_passing) continue;
    counts.set(row.finding.class_name, (counts.get(row.finding.class_name) ?? 0) + 1);
  }
  const classOrder = Object.keys(classColors);
  const rankOf = (name: string): number => {
    const rank = classOrder.indexOf(name);
    return rank < 0 ? Number.POSITIVE_INFINITY : rank;
  };
  return [...counts.entries()]
    .map(([className, count]) => ({ className, count }))
    .sort((left, right) => rankOf(left.className) - rankOf(right.className));
}

function titleOf(tile: PictureTile, counts: readonly ClassCount[]): string {
  const lines: string[] = [tile.leadRow.path];
  const frame = frameText(tile.leadRow.frame, tile.leadRow.seconds);
  if (frame !== "") lines.push(`Frame ${frame}`);
  if (tile.leadRow.kind === "status") lines.push(tile.leadRow.text);
  if (tile.isRejected) lines.push("Rejected");
  if (tile.lowestConfidence !== null) lines.push(`Lowest confidence: ${tile.lowestConfidence.toFixed(3)}`);
  for (const { className, count } of counts) lines.push(`${className}: ${count}`);
  if (tile.leadRow.outdated !== null) lines.push(`Inferred with other classes: ${tile.leadRow.outdated}`);
  return lines.join("\n");
}

/**
 * One picture under a class found on it, with its findings drawn and counted.
 */
export function PictureTileView({
  tile,
  imageSource,
  highlightedKey,
  isSelected,
  isCurrent,
  isMaskTask,
  options,
  classColors,
  outlineCache,
  onSelect,
  onOpen,
}: PictureTileViewProps) {
  const outlines = useMaskOutlines(outlineCache, tile.leadRow, isMaskTask && options.isMaskShown);
  const counts = useMemo(() => classCountsOf(tile.pictureRows, classColors), [tile.pictureRows, classColors]);
  const { leadRow } = tile;
  const isStatus = tile.groupRows.length === 0;
  const classes = [
    "gallery-tile",
    isSelected ? "selected" : "",
    isCurrent ? "current" : "",
    tile.isRejected ? "rejected" : "",
    tile.isUncertain ? "uncertain" : "",
    isStatus ? "status" : "",
  ]
    .filter((name) => name !== "")
    .join(" ");
  const frame = frameText(leadRow.frame, leadRow.seconds);
  return (
    <div
      className={classes}
      title={titleOf(tile, counts)}
      onClick={() => onSelect(leadRow)}
      onDoubleClick={() => onOpen(leadRow.path, leadRow.frame)}
    >
      <img src={imageSource} alt={leadRow.mediaName} loading="lazy" decoding="async" draggable={false} />
      <FindingOverlay
        width={leadRow.pictureWidth}
        height={leadRow.pictureHeight}
        rows={tile.pictureRows}
        outlines={outlines}
        isMaskTask={isMaskTask}
        options={options}
        classColors={classColors}
        highlightedKey={highlightedKey}
        fit="cover"
      />
      {tile.isRejected && <span className="gallery-tile-badge">Rejected</span>}
      {tile.isUncertain && tile.lowestConfidence !== null && (
        <span className="gallery-tile-badge warning">min {tile.lowestConfidence.toFixed(2)}</span>
      )}
      <div className="gallery-tile-footer">
        <span className="picture-tile-name">
          {leadRow.mediaName}
          {frame !== "" && <span className="gallery-tile-frame"> {frame}</span>}
        </span>
        {counts.length > 0 && (
          <span className="picture-tile-counts">
            {counts.map(({ className, count }) => (
              <span key={className} className="picture-tile-count">
                <span className="gallery-dot small" style={{ background: classColorOf(classColors, className) }} />
                {count}
              </span>
            ))}
          </span>
        )}
      </div>
    </div>
  );
}
