import type { UndoHistory } from "@/api/types";
import { RedoGlyph, UndoGlyph } from "./Glyphs";

interface UndoRedoButtonsProps {
  readonly history: UndoHistory;
  readonly onUndo: () => void;
  readonly onRedo: () => void;
}

/**
 * Undo and redo buttons of a section header, each saying what it would take back or apply again.
 */
export function UndoRedoButtons({ history, onUndo, onRedo }: UndoRedoButtonsProps) {
  return (
    <>
      <button
        className="section-action"
        disabled={history.undo === null}
        title={history.undo === null ? "Nothing to undo" : `Undo ${history.undo}`}
        aria-label="Undo"
        onClick={onUndo}
      >
        <UndoGlyph />
      </button>
      <button
        className="section-action"
        disabled={history.redo === null}
        title={history.redo === null ? "Nothing to redo" : `Redo ${history.redo}`}
        aria-label="Redo"
        onClick={onRedo}
      >
        <RedoGlyph />
      </button>
    </>
  );
}
