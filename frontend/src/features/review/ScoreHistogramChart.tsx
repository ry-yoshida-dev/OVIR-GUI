import { type ReactElement, type KeyboardEvent, type PointerEvent, useRef } from "react";
import { isConvertingText } from "@/behaviors/textConversion";
import { useEditableText } from "@/behaviors/useEditableText";
import { usePointerDrag } from "@/behaviors/usePointerDrag";
import { clamp } from "@/domain/numbers";
import type { ReviewMode } from "@/domain/reviewModes";
import { snappedValue } from "@/domain/reviewModes";
import type { ScoreHistogram } from "@/domain/scoreHistogram";
import { HistogramBars } from "@/components/HistogramBars";

interface ScoreHistogramChartProps {
  readonly title: string;
  readonly mode: ReviewMode;
  readonly histogram: ScoreHistogram;
  readonly threshold: number;
  readonly parentThreshold: number | null;
  readonly color: string;
  readonly isOwn: boolean;
  readonly isEditing: boolean;
  readonly isDisabled: boolean;
  readonly height: number;
  readonly onChange: (value: number) => void;
  readonly onReset: (() => void) | null;
  readonly onEditingChange: (isEditing: boolean) => void;
}

const COARSE_STEP_FACTOR = 5;

function percentOf(value: number): string {
  return `${clamp(value, 0, 1) * 100}%`;
}

/**
 * Histogram of scores with the threshold over it, moved by dragging, by the arrow keys or by typing a value.
 */
export function ScoreHistogramChart({
  title,
  mode,
  histogram,
  threshold,
  parentThreshold,
  color,
  isOwn,
  isEditing,
  isDisabled,
  height,
  onChange,
  onReset,
  onEditingChange,
}: ScoreHistogramChartProps): ReactElement {
  const area = useRef<HTMLDivElement>(null);
  const { text, setText } = useEditableText(
    isEditing ? threshold.toFixed(2) : "",
  );

  const valueAt = (clientX: number): number => {
    const bounds = area.current?.getBoundingClientRect();
    if (bounds === undefined || bounds.width <= 0) return threshold;
    return snappedValue(mode, (clientX - bounds.left) / bounds.width);
  };

  const drag = usePointerDrag<HTMLDivElement>({
    canStart: (event: PointerEvent<HTMLDivElement>) =>
      !isDisabled && event.detail <= 1,
    onDrag: (event) => {
      const value = valueAt(event.clientX);
      if (value !== threshold) onChange(value);
    },
  });

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (isDisabled || isEditing) return;
    const step = mode.step * (event.shiftKey ? COARSE_STEP_FACTOR : 1);
    switch (event.key) {
      case "ArrowLeft":
      case "ArrowDown":
        event.preventDefault();
        onChange(snappedValue(mode, threshold - step));
        break;
      case "ArrowRight":
      case "ArrowUp":
        event.preventDefault();
        onChange(snappedValue(mode, threshold + step));
        break;
      case "Enter":
        event.preventDefault();
        onEditingChange(true);
        break;
      case "Backspace":
      case "Delete":
        if (onReset !== null) {
          event.preventDefault();
          onReset();
        }
        break;
      default:
        break;
    }
  };

  const commitText = () => {
    const parsed = Number.parseFloat(text);
    // Text left as it was must not give a value that follows another threshold one of its own.
    const isEdited = text !== threshold.toFixed(2);
    if (isEdited && !Number.isNaN(parsed)) onChange(snappedValue(mode, parsed));
    onEditingChange(false);
  };

  return (
    <div
      className={`score-chart${isDisabled ? " disabled" : ""}${drag.isDragging ? " dragging" : ""}`}
      style={{ height: height + 16 }}
      tabIndex={isDisabled ? -1 : 0}
      role="slider"
      aria-label={`${mode.title}: ${title}`}
      aria-disabled={isDisabled}
      aria-valuemin={mode.minimum}
      aria-valuemax={mode.maximum}
      aria-valuenow={threshold}
      onKeyDown={handleKeyDown}
    >
      <div className="score-chart-tag-lane">
        {isEditing ? (
          <input
            className="score-chart-input"
            style={{
              left: `clamp(24px, ${percentOf(threshold)}, calc(100% - 24px))`,
            }}
            value={text}
            autoFocus
            onChange={(event) => setText(event.target.value)}
            onBlur={commitText}
            onKeyDown={(event) => {
              if (isConvertingText(event)) return;
              if (event.key === "Enter") commitText();
              else if (event.key === "Escape") onEditingChange(false);
            }}
          />
        ) : (
          <button
            type="button"
            className={`score-chart-tag${isOwn ? " own" : ""}`}
            style={{
              left: `clamp(16px, ${percentOf(threshold)}, calc(100% - 16px))`,
              background: isOwn ? color : undefined,
            }}
            disabled={isDisabled}
            title="Click to type a value"
            onClick={() => onEditingChange(true)}
          >
            {threshold.toFixed(2)}
          </button>
        )}
      </div>
      <div
        ref={area}
        className="score-chart-area"
        style={{ height }}
        title={`${mode.valueHint}\nDrag to move it, or use the arrow keys (Shift for larger steps); double-click to reset.`}
        onPointerDown={drag.onPointerDown}
        onPointerMove={drag.onPointerMove}
        onPointerUp={drag.onPointerUp}
        onPointerCancel={drag.onPointerCancel}
        onDoubleClick={() => {
          if (!isDisabled && onReset !== null) onReset();
        }}
      >
        <HistogramBars
          histogram={histogram}
          color={color}
          isHighlighted={(bin) => {
            const isAtOrAbove = histogram.middleScoreOf(bin) >= threshold;
            return mode.highlight === "at-or-above" ? isAtOrAbove : !isAtOrAbove;
          }}
        />
        {parentThreshold !== null && (
          <span
            className="score-chart-parent"
            style={{ left: percentOf(parentThreshold) }}
          />
        )}
        <span
          className="score-chart-line"
          style={{
            left: percentOf(threshold),
            background: isOwn ? color : undefined,
          }}
        />
      </div>
    </div>
  );
}
