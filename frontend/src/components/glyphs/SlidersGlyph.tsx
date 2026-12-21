import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function SlidersGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
        <path d="M2.5 4.5h6M11.5 4.5h2M2.5 11.5h2M7.5 11.5h6" />
        <circle cx="10" cy="4.5" r="1.6" />
        <circle cx="6" cy="11.5" r="1.6" />
      </g>
    </Glyph>
  );
}
