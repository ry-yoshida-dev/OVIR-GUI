import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function PlusGlyph(): ReactElement {
  return (
    <Glyph>
      <path d="M8 3.25v9.5M3.25 8h9.5" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </Glyph>
  );
}
