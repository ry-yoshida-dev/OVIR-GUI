import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function InfoGlyph(): ReactElement {
  return (
    <Glyph>
      <circle cx="8" cy="8" r="6" fill="none" stroke="currentColor" strokeWidth="1.3" />
      <path d="M8 7.25v3.75" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
      <circle cx="8" cy="5.1" r="0.85" fill="currentColor" />
    </Glyph>
  );
}
