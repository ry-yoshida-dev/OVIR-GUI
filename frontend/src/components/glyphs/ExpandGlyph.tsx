import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ExpandGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M9.75 2.25h4v4M13.75 2.25 9.25 6.75M6.25 13.75h-4v-4M2.25 13.75l4.5-4.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
