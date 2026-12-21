import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function RedoGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M10.25 3.5 13 6.25 10.25 9M12.75 6.25h-6a3.5 3.5 0 0 0 0 7H8.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
