import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ClassesGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        <path d="M2.25 3.25v3.6a1 1 0 0 0 .3.7l6.2 6.2a1 1 0 0 0 1.4 0l3.1-3.1a1 1 0 0 0 0-1.4l-6.2-6.2a1 1 0 0 0-.7-.3h-3.6a.5.5 0 0 0-.5.5Z" />
        <circle cx="5.25" cy="5.75" r="0.9" />
      </g>
    </Glyph>
  );
}
