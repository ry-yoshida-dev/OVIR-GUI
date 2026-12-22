import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function WarningGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M8 2.2 14.3 13.2H1.7Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinejoin="round"
      />
      <path d="M8 6.4v3.2" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
      <circle cx="8" cy="11.3" r="0.8" fill="currentColor" />
    </Glyph>
  );
}
