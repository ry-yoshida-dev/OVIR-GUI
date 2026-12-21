import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ExportGlyph(): ReactElement {
  return (
    <Glyph className="panel-glyph" viewBox="0 0 24 24">
      <path
        d="M12 3.5v11M7.5 10l4.5 4.5 4.5-4.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M4 14.5v4A1.5 1.5 0 0 0 5.5 20h13a1.5 1.5 0 0 0 1.5-1.5v-4"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
