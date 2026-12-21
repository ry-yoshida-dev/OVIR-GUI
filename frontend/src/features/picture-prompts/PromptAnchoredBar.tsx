import type { ReactElement } from "react";
import { classColorOf } from "@/domain/frameView";
import type { AnchoredDrawing, PicturePromptEditor } from "./usePicturePromptEditor";
import { ExemplarBar } from "./ExemplarBar";
import { ObjectBar } from "./ObjectBar";

/** Colour of a drawing whose class is not in the class list. */
const NO_CLASS_COLOR = "";

interface PromptAnchoredBarProps {
  readonly anchored: AnchoredDrawing;
  readonly editor: PicturePromptEditor;
}

/**
 * Bar next to the drawing being worked on: the object being marked, or the chosen exemplar box.
 */
export function PromptAnchoredBar({ anchored, editor }: PromptAnchoredBarProps): ReactElement {
  switch (anchored.kind) {
    case "object":
      return (
        <ObjectBar
          mark={anchored.mark}
          color={classColorOf(editor.classColors, anchored.mark.class_name, NO_CLASS_COLOR)}
          isSequential={editor.isSequential}
          onFinish={editor.finishObject}
          onRemove={editor.removeActiveObject}
          onRemoveEverywhere={editor.removeObjectEverywhere}
        />
      );
    case "exemplar":
      return (
        <ExemplarBar
          exemplar={anchored.exemplar}
          color={classColorOf(editor.classColors, anchored.exemplar.class_name, NO_CLASS_COLOR)}
          onDone={editor.deselectExemplar}
          onRemove={editor.removeSelectedExemplar}
        />
      );
    default: {
      const unknown: never = anchored;
      throw new TypeError(`Unknown anchored drawing: ${String(unknown)}`);
    }
  }
}
