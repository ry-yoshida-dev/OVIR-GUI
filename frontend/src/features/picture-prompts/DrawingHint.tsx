import type { ReactElement } from "react";
import type { DrawingTool } from "./usePicturePromptEditor";
import { commandKeyText } from "@/domain/shortcutText";

interface DrawingHintProps {
  readonly tool: DrawingTool;
  readonly activeObjectId: number | null;
  readonly isPointSupported: boolean;
  readonly isSequential: boolean;
}

interface PinMarkProps {
  readonly isPositive: boolean;
}

function PinMark({ isPositive }: PinMarkProps): ReactElement {
  return <i className={`hint-pin ${isPositive ? "positive" : "negative"}`} aria-hidden="true" />;
}

/**
 * One line over the picture saying what the next click or drag does with the chosen tool.
 */
export function DrawingHint({ tool, activeObjectId, isPointSupported, isSequential }: DrawingHintProps): ReactElement | null {
  if (tool === "exemplar") {
    return (
      <>
        <span className="lead">Drag a box around one example</span>
        <span className="muted">every look-alike is found</span>
        <span className="muted">
          <kbd>{commandKeyText()}</kbd> + drag: a look-alike to leave out
        </span>
        <span className="muted">
          <kbd>Esc</kbd> stop drawing
        </span>
      </>
    );
  }
  if (tool !== "mark") return null;
  if (!isPointSupported) {
    return (
      <>
        <span className="lead">Drag a box around each object</span>
        <span className="muted">
          <kbd>Esc</kbd> stop drawing
        </span>
      </>
    );
  }
  if (activeObjectId === null) {
    return (
      <>
        <span className="lead">
          <PinMark isPositive /> Click an object to cut it out
        </span>
        <span className="muted">or drag a box around it</span>
        <span className="muted">
          <kbd>Esc</kbd> stop drawing
        </span>
      </>
    );
  }
  return (
    <>
      <span>
        <PinMark isPositive /> Click to add a part
      </span>
      <span>
        <PinMark isPositive={false} /> <kbd>{commandKeyText()}</kbd> + click to leave a part out
      </span>
      <span className="muted">
        <kbd>N</kbd> {isSequential ? "next object; mark again on a later frame to correct it" : "next object"}
      </span>
    </>
  );
}
