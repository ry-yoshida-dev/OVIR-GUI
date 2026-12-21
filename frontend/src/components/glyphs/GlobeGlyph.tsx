import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function GlobeGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="8" cy="8" r="6.25" />
        <path d="M1.75 8h12.5M8 1.75c1.75 1.7 2.6 3.8 2.6 6.25S9.75 12.55 8 14.25C6.25 12.55 5.4 10.45 5.4 8S6.25 3.45 8 1.75" />
      </g>
    </Glyph>
  );
}
