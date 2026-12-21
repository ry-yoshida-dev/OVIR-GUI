import type { ReactElement, ReactNode } from "react";
import { onPressKeys } from "@/behaviors/pressKeys";

interface ResultsHeadingProps {
  readonly title: string;
  readonly icon?: ReactNode;
  readonly isCollapsed: boolean;
  readonly onToggle: () => void;
  readonly children?: ReactNode;
}

/**
 * Heading of a results section that folds it away, with the section's own controls beside the title.
 */
export function ResultsHeading({ title, icon, isCollapsed, onToggle, children }: ResultsHeadingProps): ReactElement {
  return (
    <div
      className={`results-heading${isCollapsed ? " collapsed" : ""}`}
      onClick={onToggle}
      title={isCollapsed ? `Show the ${title.toLowerCase()} results` : `Hide the ${title.toLowerCase()} results`}
    >
      <span className="chevron">▾</span>
      {icon}
      <span
        className="results-heading-title"
        role="button"
        tabIndex={0}
        aria-expanded={!isCollapsed}
        onKeyDown={onPressKeys(onToggle)}
      >
        {title}
      </span>
      <span className="results-heading-controls" onClick={(event) => event.stopPropagation()}>
        {children}
      </span>
    </div>
  );
}
