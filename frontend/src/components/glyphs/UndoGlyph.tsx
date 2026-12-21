import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function UndoGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M5.75 3.5 3 6.25 5.75 9M3.25 6.25h6a3.5 3.5 0 0 1 0 7H7.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
