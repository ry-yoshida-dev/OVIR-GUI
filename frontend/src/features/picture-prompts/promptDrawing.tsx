import type { MarkEntry } from "@/api/types";
import type { AnchoredContent, ViewerDrawing } from "@/features/canvas/viewerDrawing";
import type { AnchoredDrawing, PicturePromptEditor } from "./usePicturePromptEditor";
import { DrawingHint } from "./DrawingHint";
import { PromptAnchoredBar } from "./PromptAnchoredBar";
import { PromptOverlay } from "./PromptOverlay";

const DRAW_COLOR = "#ffffff";

function lastPointOf(mark: MarkEntry): [number, number] {
  const point = mark.positive_points.at(-1) ?? mark.negative_points.at(-1);
  if (point !== undefined) return point;
  return mark.box === null ? [0, 0] : [mark.box[2], mark.box[1]];
}

/** Point of the picture the bar of a drawing sits at: the last point of a mark, or the top-right corner of a box. */
function anchorPointOf(anchored: AnchoredDrawing): [number, number] {
  switch (anchored.kind) {
    case "object":
      return lastPointOf(anchored.mark);
    case "exemplar":
      return [anchored.exemplar.box[2], anchored.exemplar.box[1]];
    default: {
      const unknown: never = anchored;
      throw new TypeError(`Unknown anchored drawing: ${String(unknown)}`);
    }
  }
}

/**
 * What the picture viewer draws and takes for the picture prompt editor: the prompts over the picture, the hint of the
 * tool in use and the bar of the drawing worked on; `null` when the viewer has no drawings to show or take.
 */
export function viewerDrawingOf(editor: PicturePromptEditor): ViewerDrawing | null {
  const { prompt, anchored, isDrawing } = editor;
  if (prompt === null || !editor.isDrawingShown) return null;
  const anchoredContent: AnchoredContent | null =
    anchored === null
      ? null
      : { point: anchorPointOf(anchored), content: <PromptAnchoredBar anchored={anchored} editor={editor} /> };
  return {
    picture: editor.picture,
    color: DRAW_COLOR,
    isDrawing,
    onBox: editor.drawBox,
    onPoint: editor.tool === "mark" ? editor.drawPoint : null,
    onEmptyClick: () => editor.selectItem(null),
    overlay: (scale: number) => (
      <PromptOverlay
        prompt={prompt}
        scale={scale}
        isExemplarShown={editor.isExemplarShown}
        isMarkShown={editor.isMarkShown}
        activeObjectId={editor.activeObjectId}
        selected={editor.selected}
        hovered={editor.hovered}
        onPick={isDrawing ? null : editor.selectItem}
      />
    ),
    hint: isDrawing ? (
      <DrawingHint
        tool={editor.tool}
        activeObjectId={editor.activeMark?.object_id ?? null}
        isPointSupported={editor.isPointSupported}
        isSequential={editor.isSequential}
      />
    ) : null,
    anchored: anchoredContent,
  };
}
