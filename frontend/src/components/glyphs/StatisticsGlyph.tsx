import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function StatisticsGlyph(): ReactElement {
  return (
    <Glyph className="panel-glyph" viewBox="0 0 24 24">
      <path d="M4 20h16" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <rect x="5.5" y="11" width="3" height="6.5" rx="0.6" fill="currentColor" />
      <rect x="10.5" y="5" width="3" height="12.5" rx="0.6" fill="currentColor" />
      <rect x="15.5" y="8.5" width="3" height="9" rx="0.6" fill="currentColor" />
    </Glyph>
  );
}
