import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function KeyGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="5.25" cy="10.75" r="3" />
        <path d="M7.4 8.6l6.35-6.35M11.5 4.5l1.75 1.75M9.75 6.25l1.25 1.25" />
      </g>
    </Glyph>
  );
}
