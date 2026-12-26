import type { KeyboardEvent, ReactElement, ReactNode } from "react";
import { onPressKeys } from "@/behaviors/pressKeys";
import { ChevronGlyph } from "./glyphs/ChevronGlyph";
import "./Section.css";

interface SectionProps {
  readonly title: string;
  readonly icon: ReactNode;
  readonly count?: number;
  readonly note?: string | undefined;
  readonly isCollapsed: boolean;
  readonly onToggle: () => void;
  readonly isStretched?: boolean;
  readonly isFlush?: boolean;
  readonly actions?: ReactNode;
  /** Told the keys pressed anywhere in the section, for its shortcuts. */
  readonly onKeyDown?: (event: KeyboardEvent) => void;
  readonly children: ReactNode;
}

export function Section({ title, icon, count, note, isCollapsed, onToggle, isStretched = false, isFlush = false, actions, onKeyDown, children }: SectionProps): ReactElement {
  return (
    <section className={`section${isStretched && !isCollapsed ? " stretched" : ""}${isCollapsed ? " collapsed" : ""}`} onKeyDown={onKeyDown}>
      <div
        className="section-header is-toggle"
        role="button"
        aria-expanded={!isCollapsed}
        onClick={onToggle}
        tabIndex={0}
        onKeyDown={onPressKeys(onToggle)}
      >
        <span className="section-icon">{icon}</span>
        <span className="section-title">{title}</span>
        {count !== undefined && <span className="section-count">{count}</span>}
        {note !== undefined && <span className="section-note" title={note}>{note}</span>}
        <span className="grow" />
        {actions !== undefined && (
          <span className="section-actions" onClick={(event) => event.stopPropagation()}>
            {actions}
          </span>
        )}
        <span className="section-chevron">
          <ChevronGlyph />
        </span>
      </div>
      {!isCollapsed && <div className={`section-body${isFlush ? " flush" : ""}`}>{children}</div>}
    </section>
  );
}
