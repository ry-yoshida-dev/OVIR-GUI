import { type ReactElement, useState } from "react";
import type { ReviewMode } from "@/domain/reviewModes";
import type { ScoreHistogram } from "@/domain/scoreHistogram";
import { ResetGlyph } from "@/components/glyphs/ResetGlyph";
import { ScoreChartLabel } from "./ScoreChartLabel";
import { ScoreHistogramChart } from "./ScoreHistogramChart";

export type ScoreChartLevel = "overall" | "class" | "prompt";

interface ScoreChartRowProps {
  readonly title: string;
  readonly level: ScoreChartLevel;
  readonly mode: ReviewMode;
  readonly color: string;
  readonly histogram: ScoreHistogram;
  readonly threshold: number;
  readonly parentThreshold: number | null;
  readonly isOwn: boolean;
  readonly keptCount: number;
  readonly isExpandable?: boolean;
  readonly isExpanded?: boolean;
  readonly isDisabled?: boolean;
  readonly resetLabel: string;
  readonly onChange: (value: number) => void;
  readonly onReset: (() => void) | null;
  readonly onToggleExpanded?: () => void;
}

export const CHART_HEIGHTS: Record<ScoreChartLevel, number> = {
  overall: 44,
  class: 44,
  prompt: 30,
};

export function ScoreChartRow({
  title,
  level,
  mode,
  color,
  histogram,
  threshold,
  parentThreshold,
  isOwn,
  keptCount,
  isExpandable = false,
  isExpanded = false,
  isDisabled = false,
  resetLabel,
  onChange,
  onReset,
  onToggleExpanded,
}: ScoreChartRowProps): ReactElement {
  const [isEditing, setIsEditing] = useState(false);
  return (
    <div className={`score-chart-row ${level}`}>
      <ScoreChartLabel
        title={title}
        level={level}
        color={color}
        isExpandable={isExpandable}
        isExpanded={isExpanded}
        onToggleExpanded={onToggleExpanded}
      />
      <ScoreHistogramChart
        title={title}
        mode={mode}
        histogram={histogram}
        threshold={threshold}
        parentThreshold={parentThreshold}
        color={color}
        isOwn={isOwn}
        isEditing={isEditing}
        isDisabled={isDisabled}
        height={CHART_HEIGHTS[level]}
        onChange={onChange}
        onReset={onReset}
        onEditingChange={setIsEditing}
      />
      <span
        className={`score-chart-count${keptCount === 0 ? " empty" : ""}`}
        title="Kept findings"
      >
        {keptCount}
      </span>
      <button
        type="button"
        className={`section-action score-chart-reset${onReset === null ? " hidden" : ""}`}
        title={resetLabel}
        aria-label={`${resetLabel}: ${title}`}
        disabled={isDisabled || onReset === null}
        onClick={() => onReset?.()}
      >
        <ResetGlyph />
      </button>
    </div>
  );
}
