import type { ReactElement, ReactNode } from "react";
import type { DisplayOptions } from "@/domain/displayOptions";
import type { FindingShape, TaskView } from "@/domain/taskViews";
import { Car } from "@/features/canvas/car-pictures/Car";
import { CarBox } from "@/features/canvas/car-pictures/CarBox";
import { CarMask } from "@/features/canvas/car-pictures/CarMask";
import { CarScorePanel } from "@/features/canvas/car-pictures/CarScorePanel";
import { FrameKey } from "@/features/canvas/car-pictures/FrameKey";
import { FrameTimeline } from "@/features/canvas/car-pictures/FrameTimeline";
import { ModelKey } from "@/features/canvas/car-pictures/ModelKey";
import { Picture } from "@/features/canvas/car-pictures/Picture";
import { Tag } from "@/features/canvas/car-pictures/Tag";

interface ViewSettingsProps {
  readonly taskView: TaskView;
  readonly display: DisplayOptions;
  readonly isComparisonAvailable: boolean;
  readonly onChange: (display: DisplayOptions) => void;
}

interface Choice<Value> {
  readonly value: Value;
  readonly label: string;
  readonly picture: ReactNode;
}

const MINIMUM_LINE_WIDTH = 1;
const MAXIMUM_LINE_WIDTH = 10;
const MINIMUM_MASK_OPACITY = 0.05;
const MAXIMUM_MASK_OPACITY = 0.95;
const MASK_OPACITY_STEP = 0.05;
const REJECTED_OPACITY = 0.55;
const DROPPED_OPACITY = 0.3;
const CLASSIFICATION_TAG_X = 3;

type ShapeStyle = "outline" | "filled" | "mask" | "maskAndBox" | "box";
type TagContent = "none" | "class" | "both" | "score";

const SHAPE_CHOICES: Record<"box" | "mask", readonly Choice<ShapeStyle>[]> = {
  box: [
    { value: "outline", label: "Outline", picture: <Picture><Car /><CarBox /></Picture> },
    { value: "filled", label: "Filled", picture: <Picture><Car /><CarBox isFilled /></Picture> },
  ],
  mask: [
    { value: "mask", label: "Mask", picture: <Picture><Car /><CarMask /></Picture> },
    { value: "maskAndBox", label: "Mask + box", picture: <Picture><Car /><CarMask /><CarBox /></Picture> },
    { value: "box", label: "Box only", picture: <Picture><Car /><CarBox /></Picture> },
  ],
};

const TAG_TEXTS: Record<TagContent, string> = { none: "", class: "car", both: "car 0.92", score: "0.92" };
const TAG_CHOICES: readonly Choice<TagContent>[] = (
  [
    ["none", "None"],
    ["class", "Class"],
    ["both", "Both"],
    ["score", "Score"],
  ] as const
).map(([value, label]) => ({
  value,
  label,
  picture: (
    <Picture>
      <Car />
      <CarBox />
      <Tag text={TAG_TEXTS[value]} />
    </Picture>
  ),
}));

function shapeStyleOf(shape: "box" | "mask", display: DisplayOptions): ShapeStyle {
  if (shape === "box") return display.isFilled ? "filled" : "outline";
  if (!display.isMaskShown) return "box";
  return display.isMaskBoxShown ? "maskAndBox" : "mask";
}

function withShapeStyle(display: DisplayOptions, style: ShapeStyle): DisplayOptions {
  switch (style) {
    case "outline":
    case "filled":
      return { ...display, isFilled: style === "filled" };
    case "box":
      return { ...display, isMaskShown: false };
    case "mask":
    case "maskAndBox":
      return { ...display, isMaskShown: true, isMaskBoxShown: style === "maskAndBox" };
    default: {
      const unknown: never = style;
      throw new TypeError(`Unknown shape style: ${String(unknown)}`);
    }
  }
}

function tagContentOf(display: DisplayOptions): TagContent {
  if (display.isLabelShown) return display.isConfidenceShown ? "both" : "class";
  return display.isConfidenceShown ? "score" : "none";
}

function withTagContent(display: DisplayOptions, content: TagContent): DisplayOptions {
  return {
    ...display,
    isLabelShown: content === "class" || content === "both",
    isConfidenceShown: content === "score" || content === "both",
  };
}

interface FindingProps {
  readonly shape: FindingShape;
  readonly text: string;
  readonly opacity?: number;
  readonly isDashed?: boolean;
}

/** One finding of the shown model on the car, as the task draws it. */
function Finding({
  shape,
  text,
  opacity = 1,
  isDashed = false,
}: FindingProps): ReactElement {
  if (shape === null) return <Tag text={text} x={CLASSIFICATION_TAG_X} opacity={opacity} />;
  return (
    <g opacity={opacity}>
      <CarBox isDashed={isDashed} />
      <Tag text={text} />
    </g>
  );
}

export function ViewSettings({ taskView, display, isComparisonAvailable, onChange }: ViewSettingsProps): ReactElement {
  const shape = taskView.findingShape;
  const shapeStyle = shape === null ? null : shapeStyleOf(shape, display);
  const comparedFinding =
    shape === null ? (
      <Tag text="car 0.88" x={CLASSIFICATION_TAG_X} y={14} isCompared />
    ) : (
      <CarBox x={17} y={17} width={44} height={21} isCompared />
    );
  const shownFinding = <Finding shape={shape} text="car 0.92" />;

  return (
    <div className="view-settings">
      {shape !== null && shapeStyle !== null ? (
        <section className="view-settings-section">
          <h3 className="view-settings-heading">Shape</h3>
          <ChoiceTiles
            label="Shape"
            choices={SHAPE_CHOICES[shape]}
            selected={shapeStyle}
            onSelect={(style) => onChange(withShapeStyle(display, style))}
          />
          <div className="view-settings-sliders">
            <label htmlFor="view-line-width">Line width</label>
            <input
              id="view-line-width"
              type="range"
              min={MINIMUM_LINE_WIDTH}
              max={MAXIMUM_LINE_WIDTH}
              step={1}
              value={display.lineWidth}
              onChange={(event) => onChange({ ...display, lineWidth: Number(event.target.value) })}
            />
            <output htmlFor="view-line-width">{display.lineWidth} px</output>
            {shape === "mask" && (
              <>
                <label htmlFor="view-mask-opacity" className={shapeStyle === "box" ? "disabled" : ""}>
                  Mask opacity
                </label>
                <input
                  id="view-mask-opacity"
                  type="range"
                  min={MINIMUM_MASK_OPACITY}
                  max={MAXIMUM_MASK_OPACITY}
                  step={MASK_OPACITY_STEP}
                  value={display.maskOpacity}
                  disabled={shapeStyle === "box"}
                  onChange={(event) => onChange({ ...display, maskOpacity: Number(event.target.value) })}
                />
                <output htmlFor="view-mask-opacity" className={shapeStyle === "box" ? "disabled" : ""}>
                  {Math.round(display.maskOpacity * 100)}%
                </output>
              </>
            )}
          </div>
        </section>
      ) : null}
      {shape !== null ? (
        <section className="view-settings-section">
          <h3 className="view-settings-heading">Tag on each finding</h3>
          <ChoiceTiles
            label="Tag on each finding"
            choices={TAG_CHOICES}
            selected={tagContentOf(display)}
            onSelect={(content) => onChange(withTagContent(display, content))}
          />
        </section>
      ) : (
        <section className="view-settings-section">
          <h3 className="view-settings-heading">On each picture</h3>
          <ChoiceRow
            name="Confidence"
            choices={showOrHide(<Tag text="car 0.92" x={CLASSIFICATION_TAG_X} />, <Tag text="car" x={CLASSIFICATION_TAG_X} />)}
            selected={display.isConfidenceShown}
            onSelect={(isShown) => onChange({ ...display, isConfidenceShown: isShown })}
          />
          <ChoiceRow
            name="Confidence panel"
            choices={showOrHide(
              <>
                {shownFinding}
                <CarScorePanel />
              </>,
              shownFinding,
            )}
            selected={display.isScorePanelShown}
            onSelect={(isShown) => onChange({ ...display, isScorePanelShown: isShown })}
          />
        </section>
      )}
      <section className="view-settings-section">
        <h3 className="view-settings-heading">Findings that are not kept</h3>
        <ChoiceRow
          name="Unchecked findings"
          choices={showOrHide(<Finding shape={shape} text="car 0.81" opacity={REJECTED_OPACITY} isDashed />, null)}
          selected={display.isRejectedShown}
          onSelect={(isShown) => onChange({ ...display, isRejectedShown: isShown })}
        />
        <ChoiceRow
          name="Dropped in Review"
          choices={showOrHide(<Finding shape={shape} text="car 0.12" opacity={DROPPED_OPACITY} />, null, "Faded")}
          selected={display.belowMinimum === "dim"}
          onSelect={(isShown) => onChange({ ...display, belowMinimum: isShown ? "dim" : "hide" })}
        />
      </section>
      <section className="view-settings-section">
        <h3 className="view-settings-heading">Compare two models</h3>
        <ChoiceRow
          name="Compared model"
          note={isComparisonAvailable ? undefined : "None chosen yet"}
          legend={
            <span className="view-settings-legend">
              <span>
                <ModelKey isCompared={false} isLine={shape !== null} />
                Shown
              </span>
              <span>
                <ModelKey isCompared isLine={shape !== null} />
                Compared
              </span>
            </span>
          }
          isDisabled={!isComparisonAvailable}
          choices={showOrHide(
            <>
              {shownFinding}
              {comparedFinding}
            </>,
            shownFinding,
          )}
          selected={display.isComparedShown}
          onSelect={(isShown) => onChange({ ...display, isComparedShown: isShown })}
        />
      </section>
      {shape !== null && (
        <section className="view-settings-section">
          <h3 className="view-settings-heading">Video frames between samples</h3>
          <ChoiceTiles
            label="Video frames between samples"
            choices={[
              { value: true, label: "Estimate positions", picture: <FrameTimeline isEstimated /> },
              { value: false, label: "Sampled frames only", picture: <FrameTimeline isEstimated={false} /> },
            ]}
            selected={display.isInterpolated}
            onSelect={(isInterpolated) => onChange({ ...display, isInterpolated })}
          />
          <span className="view-settings-legend">
            <span>
              <FrameKey isEstimated={false} />
              Inferred
            </span>
            <span>
              <FrameKey isEstimated />
              Estimated
            </span>
          </span>
        </section>
      )}
    </div>
  );
}

/** The two pictures of a show-or-hide choice, both drawn over the car. */
function showOrHide(shown: ReactNode, hidden: ReactNode, shownLabel = "Show"): readonly Choice<boolean>[] {
  return [
    {
      value: true,
      label: shownLabel,
      picture: (
        <Picture>
          <Car />
          {shown}
        </Picture>
      ),
    },
    {
      value: false,
      label: "Hide",
      picture: (
        <Picture>
          <Car />
          {hidden}
        </Picture>
      ),
    },
  ];
}

interface ChoiceTilesProps<Value> {
  readonly label: string;
  readonly choices: readonly Choice<Value>[];
  readonly selected: Value;
  readonly isDisabled?: boolean;
  readonly onSelect: (value: Value) => void;
}

function ChoiceTiles<Value>({ label, choices, selected, isDisabled = false, onSelect }: ChoiceTilesProps<Value>): ReactElement {
  return (
    <div className="view-choice-tiles" role="group" aria-label={label} style={{ gridTemplateColumns: `repeat(${choices.length}, 1fr)` }}>
      {choices.map((choice) => (
        <button
          key={choice.label}
          type="button"
          className="view-choice"
          aria-pressed={choice.value === selected}
          disabled={isDisabled}
          onClick={() => onSelect(choice.value)}
        >
          {choice.picture}
          <span>{choice.label}</span>
        </button>
      ))}
    </div>
  );
}

interface ChoiceRowProps extends Omit<ChoiceTilesProps<boolean>, "label"> {
  readonly name: string;
  readonly note?: string;
  readonly legend?: ReactNode;
}

function ChoiceRow({ name, note, legend, isDisabled = false, ...tiles }: ChoiceRowProps): ReactElement {
  return (
    <div className={`view-choice-row${isDisabled ? " disabled" : ""}`}>
      <div className="view-choice-name">
        {name}
        {note !== undefined && <span className="view-choice-note">{note}</span>}
        {legend}
      </div>
      <ChoiceTiles label={name} isDisabled={isDisabled} {...tiles} />
    </div>
  );
}
