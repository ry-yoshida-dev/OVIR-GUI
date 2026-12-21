import type { ReactNode } from "react";
import type { LabelModeValue } from "@/api/types";
import { Picture } from "@/features/canvas/car-pictures/Picture";

interface LabelModePictureProps {
  readonly mode: LabelModeValue;
}

/** Scores of classes A, B and C for one picture, against the minimum set in the Review panel. */
const SCORES = [0.9, 0.7, 0.2];
const CLASS_NAMES = ["A", "B", "C"];
const MINIMUM = 0.5;
const BASE_Y = 34;
const TOP_Y = 6;
const BAR_WIDTH = 9;
const BAR_GAP = 5;
const BARS_LEFT = 8;
const CHART_LEFT = 4;
const CHART_RIGHT = 52;
const PICTURE_WIDTH = 112;
const PICTURE_HEIGHT = 46;
/** The chart with its letters, the arrow and the label block share one vertical center; the arrow sits midway between. */
const CENTER_Y = 24.5;
const LABEL_Y = CENTER_Y + 3.5;
const ARROW_Y = CENTER_Y;
const ARROW_HEAD = 4;
const LABEL_LEFT = 70;
const ARROW_LEFT = CHART_RIGHT + 4;
const ARROW_RIGHT = LABEL_LEFT - 4;

const IS_KEPT: Record<LabelModeValue, (score: number, index: number) => boolean> = {
  single_label: (_, index) => index === 0,
  multi_label: (score) => score >= MINIMUM,
};

function yOf(score: number): number {
  return BASE_Y - score * (BASE_Y - TOP_Y);
}

/**
 * Bars of the class scores with the minimum as a dashed line, then an arrow to the label the picture gets in this label
 * mode, marked with a tag.
 */
export function LabelModePicture({ mode }: LabelModePictureProps): ReactNode {
  const isKept = IS_KEPT[mode];
  const minimumY = yOf(MINIMUM);
  const kept = CLASS_NAMES.filter((_, index) => isKept(SCORES[index] ?? 0, index));
  return (
    <Picture width={PICTURE_WIDTH} height={PICTURE_HEIGHT}>
      {SCORES.map((score, index) => {
        const x = BARS_LEFT + index * (BAR_WIDTH + BAR_GAP);
        return (
          <g key={CLASS_NAMES[index]}>
            <rect
              className={`car-picture-score${isKept(score, index) ? " kept" : ""}`}
              x={x}
              y={yOf(score)}
              width={BAR_WIDTH}
              height={BASE_Y - yOf(score)}
            />
            <text className="car-picture-score-name" x={x + BAR_WIDTH / 2} y={BASE_Y + 9}>
              {CLASS_NAMES[index]}
            </text>
          </g>
        );
      })}
      <line className="car-picture-axis" x1={CHART_LEFT} y1={BASE_Y} x2={CHART_RIGHT} y2={BASE_Y} />
      <line className="car-picture-minimum" x1={CHART_LEFT} y1={minimumY} x2={CHART_RIGHT} y2={minimumY} />
      <text className="car-picture-minimum-name" x={CHART_RIGHT} y={minimumY - 2}>
        min
      </text>
      <line className="car-picture-time" x1={ARROW_LEFT} y1={ARROW_Y} x2={ARROW_RIGHT - ARROW_HEAD} y2={ARROW_Y} />
      <path className="car-picture-time-head" d={`M${ARROW_RIGHT} ${ARROW_Y} l-${ARROW_HEAD} -3 v6 Z`} />
      <path
        className="car-picture-output-icon"
        fillRule="evenodd"
        transform={`rotate(45 ${LABEL_LEFT + 4.5} ${LABEL_Y - 10.5})`}
        d={`M${LABEL_LEFT + 3} ${LABEL_Y - 14} h6 v7 h-6 l-3 -3.5 Z M${LABEL_LEFT + 4} ${LABEL_Y - 10.5} m-1 0 a1 1 0 1 0 2 0 a1 1 0 1 0 -2 0 Z`}
      />
      <text className="car-picture-output-name" x={LABEL_LEFT + 13} y={LABEL_Y - 7}>
        Label
      </text>
      <text className="car-picture-output" x={LABEL_LEFT} y={LABEL_Y + 7}>
        {kept.join(", ")}
      </text>
    </Picture>
  );
}
