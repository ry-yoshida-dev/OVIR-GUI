import type { ReactElement } from "react";
import { Glyph } from "./Glyph";

export function ClassFoldersGlyph(): ReactElement {
  return (
    <Glyph>
      <path
        d="M1.75 4.25A1 1 0 0 1 2.75 3.25h3.5l1.5 1.5h5.5a1 1 0 0 1 1 1v6.5a1 1 0 0 1-1 1H2.75a1 1 0 0 1-1-1z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.2"
        strokeLinejoin="round"
      />
    </Glyph>
  );
}
