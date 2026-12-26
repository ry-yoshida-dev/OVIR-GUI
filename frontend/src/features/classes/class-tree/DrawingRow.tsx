import type { ReactNode } from "react";
import type { ClassDrawing } from "@/api/types";
import { countedNoun } from "@/domain/statisticsFormat";
import { treeItemAttributes, type TreePlace } from "./classTreeModel";
import { DrawingThumbnail } from "./DrawingThumbnail";

interface DrawingRowProps {
  readonly drawing: ClassDrawing;
  readonly color: string;
  readonly place: TreePlace;
  readonly isSelected: boolean;
  readonly isUsed: boolean;
  readonly onSelect: () => void;
}

/**
 * Counts of what the drawing holds, e.g. "3 points" or "2 points · 1 box".
 */
function contentTextOf(drawing: ClassDrawing): string {
  if (drawing.kind === "exemplar") return countedNoun(drawing.boxes.length, "box", "boxes");
  const pointCount = drawing.positive_points.length + drawing.negative_points.length;
  return [
    pointCount > 0 ? countedNoun(pointCount, "point") : "",
    drawing.box !== null ? "1 box" : "",
  ]
    .filter((part) => part !== "")
    .join(" · ");
}

/**
 * Row of a point, box or exemplar prompt drawn on one picture, named after the picture.
 */
export function DrawingRow({ drawing, color, place, isSelected, isUsed, onSelect }: DrawingRowProps): ReactNode {
  const content = contentTextOf(drawing);
  const unusedTitle =
    drawing.kind === "exemplar"
      ? "The selected model does not take exemplar prompts"
      : drawing.box === null
        ? "The selected model does not take point prompts"
        : "The selected model does not take box prompts";
  return (
    <div
      {...treeItemAttributes(2, isSelected, place)}
      className={["tree-row child", isSelected ? "selected" : "", isUsed ? "" : "unused"].join(" ")}
      title={isUsed ? `${content} on ${drawing.label}; click to show it` : unusedTitle}
      onClick={onSelect}
    >
      <DrawingThumbnail drawing={drawing} color={color} />
      <span className="label">{drawing.label}</span>
      {!isUsed && <span className="unused-tag">unused</span>}
      <span className="faint small">{content}</span>
    </div>
  );
}
