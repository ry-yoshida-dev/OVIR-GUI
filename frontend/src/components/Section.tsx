import type { ReactNode } from "react";
import { ChevronGlyph } from "./Glyphs";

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
  readonly children: ReactNode;
}

export function Section({ title, icon, count, note, isCollapsed, onToggle, isStretched = false, isFlush = false, actions, children }: SectionProps) {
  return (
    <section className={`section${isStretched && !isCollapsed ? " stretched" : ""}${isCollapsed ? " collapsed" : ""}`}>
      <div
        className="section-header is-toggle"
        role="button"
        tabIndex={0}
        aria-expanded={!isCollapsed}
        onClick={onToggle}
        onKeyDown={(event) => {
          if (event.target !== event.currentTarget || (event.key !== "Enter" && event.key !== " ")) return;
          event.preventDefault();
          onToggle();
        }}
      >
        <span className="section-icon">{icon}</span>
        <span className="section-title">{title}</span>
        {count !== undefined && <span className="section-count">{count}</span>}
        {note !== undefined && <span className="section-note">{note}</span>}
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
