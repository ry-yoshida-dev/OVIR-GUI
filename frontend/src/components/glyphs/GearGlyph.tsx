import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function GearGlyph(): ReactElement {
  return (
    <Glyph>
      <g fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
        <path d="M6.50 3.65L6.67 2.25A1.45 1.45 0 0 1 9.33 2.25L9.50 3.65A4.6 4.6 0 0 1 11.02 4.53L12.31 3.98A1.45 1.45 0 0 1 13.64 6.28L12.52 7.12A4.6 4.6 0 0 1 12.52 8.88L13.64 9.72A1.45 1.45 0 0 1 12.31 12.02L11.02 11.47A4.6 4.6 0 0 1 9.50 12.35L9.33 13.75A1.45 1.45 0 0 1 6.67 13.75L6.50 12.35A4.6 4.6 0 0 1 4.98 11.47L3.69 12.02A1.45 1.45 0 0 1 2.36 9.72L3.48 8.88A4.6 4.6 0 0 1 3.48 7.12L2.36 6.28A1.45 1.45 0 0 1 3.69 3.98L4.98 4.53A4.6 4.6 0 0 1 6.50 3.65Z" />
        <circle cx="8" cy="8" r="1.9" />
      </g>
    </Glyph>
  );
}
