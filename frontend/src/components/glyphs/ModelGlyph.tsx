import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ModelGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        <path d="M8 1.75 13.5 4.75v6.5L8 14.25 2.5 11.25v-6.5Z" />
        <path d="M2.5 4.75 8 7.75l5.5-3M8 7.75v6.5" />
      </g>
    </Glyph>
  );
}
