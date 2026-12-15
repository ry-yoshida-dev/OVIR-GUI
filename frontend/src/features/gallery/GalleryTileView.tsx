import type { GalleryTile } from "@/domain/galleryGroups";
import { frameText, type TableRow } from "@/domain/resultTable";
import { ScoreSpectrum } from "./ScoreSpectrum";

interface GalleryTileViewProps {
  readonly tile: GalleryTile;
  readonly color: string | null;
  readonly imageSource: string;
  readonly isSelected: boolean;
  readonly isCurrent: boolean;
  readonly isConfidenceShown: boolean;
  readonly colorOf: (className: string) => string;
  readonly onSelect: (row: TableRow) => void;
  readonly onOpen: (path: string, frame: number | null) => void;
}

const LISTED_SCORE_COUNT = 5;

function titleOf(tile: GalleryTile): string {
  const lines: string[] = [tile.row.path];
  const frame = frameText(tile.row.frame, tile.row.seconds);
  if (frame !== "") lines.push(`Frame ${frame}`);
  if (tile.finding !== null) {
    if (!tile.finding.is_accepted) lines.push("Rejected");
    if (!tile.finding.is_passing) lines.push("Low confidence: under the Confidence ≥ cut");
  } else if (tile.row.kind === "status") {
    lines.push(tile.row.text);
  }
  if (tile.margin !== null) lines.push(`Lead: ${tile.margin.toFixed(3)}`);
  for (const [rank, score] of tile.scores.slice(0, LISTED_SCORE_COUNT).entries()) {
    lines.push(`${rank + 1}. ${score.class_name} ${score.score.toFixed(3)}`);
  }
  const unlistedCount = tile.scores.length - LISTED_SCORE_COUNT;
  if (unlistedCount > 0) lines.push(`+${unlistedCount} more classes`);
  if (tile.row.outdated !== null) lines.push(`Inferred with other classes: ${tile.row.outdated}`);
  return lines.join("\n");
}

/**
 * One picture under the class it was given, with its score and the best classes beside it.
 */
export function GalleryTileView({
  tile,
  color,
  imageSource,
  isSelected,
  isCurrent,
  isConfidenceShown,
  colorOf,
  onSelect,
  onOpen,
}: GalleryTileViewProps) {
  const { row, finding } = tile;
  const isRejected = finding !== null && !finding.is_accepted;
  const isBelowMinimum = finding !== null && !finding.is_passing;
  const classes = [
    "gallery-tile",
    isSelected ? "selected" : "",
    isCurrent ? "current" : "",
    isRejected ? "rejected" : "",
    isBelowMinimum ? "below-minimum" : "",
    tile.isUncertain ? "uncertain" : "",
    finding === null ? "status" : "",
  ]
    .filter((name) => name !== "")
    .join(" ");
  const frame = frameText(row.frame, row.seconds);
  return (
    <div
      className={classes}
      title={titleOf(tile)}
      onClick={() => onSelect(row)}
      onDoubleClick={() => onOpen(row.path, row.frame)}
    >
      <img src={imageSource} alt={row.mediaName} loading="lazy" decoding="async" draggable={false} />
      <div className="gallery-tile-name">
        {row.mediaName}
        {frame !== "" && <span className="gallery-tile-frame"> {frame}</span>}
      </div>
      {isRejected && <span className="gallery-tile-badge">Rejected</span>}
      {!isRejected && isBelowMinimum && <span className="gallery-tile-badge">Low confidence</span>}
      {!isRejected && !isBelowMinimum && tile.isUncertain && tile.margin !== null && (
        <span className="gallery-tile-badge warning">Δ {tile.margin.toFixed(2)}</span>
      )}
      <div className="gallery-tile-footer">
        {finding !== null && (
          <span className="gallery-tile-score">
            <span className="gallery-dot small" style={{ background: color ?? colorOf(finding.class_name) }} />
            {isConfidenceShown && finding.confidence.toFixed(3)}
          </span>
        )}
        <ScoreSpectrum scores={tile.scores.slice(0, LISTED_SCORE_COUNT)} colorOf={colorOf} />
      </div>
    </div>
  );
}
