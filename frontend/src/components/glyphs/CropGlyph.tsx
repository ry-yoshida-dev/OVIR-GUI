import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function CropGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M4.25 1.25v10.5h10.5M1.25 4.25h10.5v10.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
