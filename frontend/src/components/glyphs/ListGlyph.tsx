import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ListGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M6 4.25h7M6 8h7M6 11.75h7M3 4.25h.01M3 8h.01M3 11.75h.01"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </Glyph>
  );
}
