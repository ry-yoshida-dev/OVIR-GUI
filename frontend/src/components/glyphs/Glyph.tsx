import type { ReactElement, ReactNode } from "react";
import "./Glyph.css";

export type GlyphClassName =
  | "icon-glyph"
  | "panel-glyph"
  | "chevron-glyph"
  | "save-glyph"
  | "media-kind-glyph"
  | "task-glyph";

export interface GlyphProps {
  readonly className?: GlyphClassName;
  readonly viewBox?: string;
  readonly children: ReactNode;
}

/**
 * Inline SVG icon taking the color of the text around it; hidden from assistive technology.
 */
export function Glyph({
  className = "icon-glyph",
  viewBox = "0 0 16 16",
  children,
}: GlyphProps): ReactElement {
  return (
    <svg className={className} viewBox={viewBox} aria-hidden="true">
      {children}
    </svg>
  );
}
