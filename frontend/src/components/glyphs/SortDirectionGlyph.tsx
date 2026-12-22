import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

interface SortDirectionGlyphProps {
  readonly isDescending: boolean;
}

export function SortDirectionGlyph({ isDescending }: SortDirectionGlyphProps): ReactElement {
  return (
    <Glyph>
      <path
        d={isDescending ? "M8 2.5v11M4 9.5l4 4 4-4" : "M8 13.5v-11M4 6.5l4-4 4 4"}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
