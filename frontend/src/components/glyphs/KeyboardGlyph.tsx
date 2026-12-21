import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function KeyboardGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round">
        <rect x="1.5" y="4" width="13" height="8.5" rx="1.5" />
        <path d="M4 7h1M7.5 7h1M11 7h1M4.5 10h7" />
      </g>
    </Glyph>
  );
}
