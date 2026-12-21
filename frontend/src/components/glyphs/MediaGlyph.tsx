import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function MediaGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2" y="3" width="12" height="10" rx="1.5" />
        <circle cx="5.75" cy="6.5" r="1.1" />
        <path d="M2.5 11.5 6 8.25l2.5 2.25 2-1.75 3 2.75" />
      </g>
    </Glyph>
  );
}
