import { type ReactElement, useState } from "react";
import { onPressKeys } from "@/behaviors/pressKeys";
import type { FramePayload } from "@/api/types";
import type { DisplayOptions } from "@/domain/displayOptions";
import { type ClassColors, classColorOf, comparedOf } from "@/domain/frameView";
import { clamp } from "@/domain/numbers";

interface ScorePanelProps {
  readonly frame: FramePayload;
  readonly listedIndices: Set<number> | null;
  readonly options: DisplayOptions;
  readonly classColors: ClassColors;
  readonly onSelectFinding: (index: number) => void;
}

const SCORE_LINES = 5;

/**
 * Best class scores of the shown picture, on which a class that became a finding selects it.
 */
export function ScorePanel({ frame, listedIndices, options, classColors, onSelectFinding }: ScorePanelProps): ReactElement | null {
  const [isExpanded, setIsExpanded] = useState<boolean>(false);
  const findingOf = new Map(frame.findings.map((finding) => [finding.class_name, finding] as const));
  const isRejected = (className: string): boolean => findingOf.get(className)?.is_accepted === false;
  const scores = options.isRejectedShown
    ? frame.scores
    : frame.scores.filter((score) => !isRejected(score.class_name));
  if (scores.length === 0 || !options.isScorePanelShown) return null;
  const hiddenCount = scores.length - SCORE_LINES;
  const isKept = (className: string): boolean => {
    const finding = findingOf.get(className);
    return (
      finding !== undefined &&
      finding.is_accepted &&
      finding.is_passing &&
      (listedIndices?.has(finding.index) ?? true)
    );
  };
  const compared = comparedOf(frame, options);
  const colorOf = (className: string) => classColorOf(classColors, className);
  return (
    <div className="score-panel">
      {(isExpanded ? scores : scores.slice(0, SCORE_LINES)).map((score) => {
        const finding = findingOf.get(score.class_name);
        const select = finding === undefined ? undefined : () => onSelectFinding(finding.index);
        return (
        <div
          key={score.class_name}
          className={`score-line${isKept(score.class_name) ? " top" : ""}${isRejected(score.class_name) ? " rejected" : ""}`}
          title={`${score.class_name}: confidence ${score.score.toFixed(4)}, logit ${score.logit.toFixed(3)}${score.similarity === null ? "" : `, similarity ${score.similarity.toFixed(4)}`}, matched prompt "${score.matched_prompt}"`}
          role={select === undefined ? undefined : "button"}
          tabIndex={select === undefined ? undefined : 0}
          onClick={select}
          onKeyDown={select === undefined ? undefined : onPressKeys(select)}
        >
          <span className="swatch" style={{ background: colorOf(score.class_name) }} />
          <span className="name">{score.class_name}</span>
          <span className="bar">
            <span style={{ width: `${clamp(score.score, 0, 1) * 100}%`, background: colorOf(score.class_name) }} />
          </span>
          {options.isConfidenceShown && <span className="value">{score.score.toFixed(3)}</span>}
        </div>
        );
      })}
      {hiddenCount > 0 && (
        <button type="button" className="score-more" onClick={() => setIsExpanded(!isExpanded)}>
          {isExpanded ? "Show less" : `+${hiddenCount} more`}
        </button>
      )}
      {compared !== null && compared.top_class !== null && (
        <div className="score-line compared" title={compared.model_name}>
          <span className="swatch" style={{ background: colorOf(compared.top_class) }} />
          <span className="name">
            {compared.model_name}: {compared.top_class}
          </span>
        </div>
      )}
    </div>
  );
}
