import type { ReactElement, ReactNode } from "react";
import { WarningGlyph } from "./glyphs/WarningGlyph";
import "./WarningStrip.css";

interface WarningStripProps {
  /** What the person should know. */
  readonly children: ReactNode;
  /** Button that resolves it, at the end of the strip. */
  readonly action?: ReactNode;
}

/**
 * Strip warning that what is shown is incomplete, with the action that completes it.
 */
export function WarningStrip({ children, action }: WarningStripProps): ReactElement {
  return (
    <div className="warning-strip" role="status">
      <span className="warning-strip-mark">
        <WarningGlyph />
      </span>
      <span className="grow">{children}</span>
      {action}
    </div>
  );
}
