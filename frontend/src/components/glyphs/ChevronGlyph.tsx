import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ChevronGlyph(): ReactElement {
  return (
    <Glyph className="chevron-glyph">
      <path d="M4.5 6.25 8 9.75l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </Glyph>
  );
}
