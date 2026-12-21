import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function AnnotationsGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M3.5 1.75h5.75l3.25 3.25v9.25h-9z" />
        <path d="M9.25 1.75V5h3.25M5.75 8h4.5M5.75 10.5h4.5M5.75 13h2.5" />
      </g>
    </Glyph>
  );
}
