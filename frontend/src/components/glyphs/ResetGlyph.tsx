import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ResetGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M3.1 8a4.9 4.9 0 1 0 1.45-3.48M3.1 2.9v2.6h2.6"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
