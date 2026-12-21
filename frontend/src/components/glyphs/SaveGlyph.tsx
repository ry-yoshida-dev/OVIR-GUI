import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function SaveGlyph(): ReactElement {
  return (
    <Glyph className="save-glyph" viewBox="0 0 24 24">
      <path
        d="M5 3.5h11.2l3.3 3.3V19a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V5A1.5 1.5 0 0 1 5 3.5z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path d="M7.5 3.5v5h8v-5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
      <rect x="12" y="4.8" width="2" height="2.4" fill="currentColor" />
      <rect x="6.5" y="13" width="11" height="7.5" rx="0.8" fill="none" stroke="currentColor" strokeWidth="1.6" />
    </Glyph>
  );
}
