import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function LockGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round">
        <rect x="3" y="7" width="10" height="7.25" rx="1.5" />
        <path d="M5.25 7V5a2.75 2.75 0 0 1 5.5 0v2" />
      </g>
    </Glyph>
  );
}
