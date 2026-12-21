import type { ReactElement } from "react";
import { onPressKeys } from "@/behaviors/pressKeys";
import type { ScoreChartLevel } from "./ScoreChartRow";

interface ScoreChartLabelProps {
  readonly title: string;
  readonly level: ScoreChartLevel;
  readonly color: string;
  readonly isExpandable: boolean;
  readonly isExpanded: boolean;
  readonly onToggleExpanded?: () => void;
}

/**
 * Name of a score chart, which folds and unfolds the prompts of a class.
 */
export function ScoreChartLabel({
  title,
  level,
  color,
  isExpandable,
  isExpanded,
  onToggleExpanded,
}: ScoreChartLabelProps): ReactElement {
  return (
    <div
      className={`score-chart-label${isExpandable ? " expandable" : ""}`}
      title={
        isExpandable
          ? `${title}: click to ${isExpanded ? "fold" : "unfold"} its prompts`
          : title
      }
      onClick={isExpandable ? onToggleExpanded : undefined}
      {...(isExpandable && onToggleExpanded !== undefined
        ? { role: "button", tabIndex: 0, "aria-expanded": isExpanded, onKeyDown: onPressKeys(onToggleExpanded) }
        : {})}
    >
      {level === "class" && (
        <span
          className={`chevron${isExpanded ? " expanded" : ""}${isExpandable ? "" : " hidden"}`}
        >
          ▸
        </span>
      )}
      {level !== "prompt" && (
        <span className="score-chart-dot" style={{ background: color }} />
      )}
      <span className="score-chart-name">
        {level === "prompt" ? `“${title}”` : title}
      </span>
    </div>
  );
}
