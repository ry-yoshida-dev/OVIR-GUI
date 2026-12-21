import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function CheckGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M3 8.5l3.2 3L13 4.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
