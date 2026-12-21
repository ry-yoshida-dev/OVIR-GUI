import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function FindingsGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        <rect x="2.25" y="2.25" width="7" height="7" rx="1" />
        <rect x="6.75" y="6.75" width="7" height="7" rx="1" />
      </g>
    </Glyph>
  );
}
