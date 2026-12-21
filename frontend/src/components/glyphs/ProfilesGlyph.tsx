import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ProfilesGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        <path d="M8 2.25 14 5.25 8 8.25 2 5.25Z" />
        <path d="M2 8.25l6 3 6-3M2 11.25l6 3 6-3" />
      </g>
    </Glyph>
  );
}
