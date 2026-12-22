import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function SortGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M5 2.5v11M2.5 11 5 13.5 7.5 11M11 13.5v-11M8.5 5 11 2.5 13.5 5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
