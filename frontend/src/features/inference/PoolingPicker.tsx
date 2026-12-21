import type { ReactElement } from "react";
import { PicturePicker } from "@/components/PicturePicker";
import { Car } from "@/features/canvas/car-pictures/Car";
import { Picture } from "@/features/canvas/car-pictures/Picture";
import { Placed } from "@/features/canvas/car-pictures/Placed";

interface PoolingPickerProps {
  /** Poolings the model offers, by their names in the classifier library. */
  readonly poolings: readonly string[];
  readonly chosen: string;
  readonly isDisabled: boolean;
  readonly onChoose: (pooling: string) => void;
}

interface Pooling {
  readonly title: string;
  /** Whether the model was trained with this pooling. */
  readonly isTrained: boolean;
  /** How much each patch, row by row, adds to the summary. */
  readonly weights: readonly (readonly Weight[])[];
}

type Weight = "low" | "middle" | "high";

const COLUMNS = 4;
const ROWS = 3;
const CELL = 11;
const PICTURE_HEIGHT = 44;
const CENTER_Y = PICTURE_HEIGHT / 2;
const PADDING = 4;
const GRID_X = PADDING;
const GRID_Y = CENTER_Y - (ROWS * CELL) / 2;
const GRID_RIGHT = GRID_X + COLUMNS * CELL;
const ARROW_SPACE = 3;
const ARROW_LEFT = GRID_RIGHT + ARROW_SPACE;
const ARROW_RIGHT = ARROW_LEFT + 14;
const ARROW_HEAD = 4;
/** The summary the prompts are compared with, as a short column of numbers. */
const SUMMARY_X = ARROW_RIGHT + ARROW_SPACE;
const SUMMARY_CELLS = 4;
const SUMMARY_CELL = 7;
const SUMMARY_Y = CENTER_Y - (SUMMARY_CELLS * SUMMARY_CELL) / 2;
const PICTURE_WIDTH = SUMMARY_X + SUMMARY_CELL + PADDING;
/** A small car off the center, over the two bottom-right patches; its body spans 13 to 51 across and 14 to 35 down. */
const CAR_SCALE = 0.44;
const CAR_LEFT = GRID_X + 2.2 * CELL;
const CAR_TOP = GRID_Y + 2 * CELL + 0.5;

/** The model weighs most the patches holding the car, those around it less, the rest little. */
const MODEL_WEIGHTS: readonly (readonly Weight[])[] = [
  ["low", "low", "low", "low"],
  ["low", "low", "middle", "middle"],
  ["low", "middle", "high", "high"],
];
const EVEN_WEIGHTS: readonly (readonly Weight[])[] = Array.from({ length: ROWS }, () => Array.from({ length: COLUMNS }, () => "middle"));

const POOLINGS: Record<string, Pooling> = {
  /** The class token and attention pooling both let the trained model weigh the patches, so they read the same. */
  class_token: { title: "Weighted by the model", isTrained: true, weights: MODEL_WEIGHTS },
  attention: { title: "Weighted by the model", isTrained: true, weights: MODEL_WEIGHTS },
  patch_mean: { title: "Plain average", isTrained: false, weights: EVEN_WEIGHTS },
};

function poolingOf(name: string): Pooling {
  return POOLINGS[name] ?? { title: name, isTrained: false, weights: EVEN_WEIGHTS };
}

interface PoolingDiagramProps {
  readonly weights: Pooling["weights"];
}

/**
 * How one pooling sums up a picture cut into patches: every cell is shaded by how much it adds to the summary, which
 * an arrow leads to.
 */
function PoolingDiagram({ weights }: PoolingDiagramProps): ReactElement {
  return (
    <Picture width={PICTURE_WIDTH} height={PICTURE_HEIGHT}>
      {weights.flatMap((row, rowIndex) =>
        row.map((weight, columnIndex) => (
          <rect
            key={`${rowIndex}-${columnIndex}`}
            className={`car-picture-unit-hit ${weight === "low" ? "faint" : weight === "high" ? "heavy" : ""}`}
            x={GRID_X + columnIndex * CELL}
            y={GRID_Y + rowIndex * CELL}
            width={CELL}
            height={CELL}
          />
        )),
      )}
      <Placed x={CAR_LEFT - 13 * CAR_SCALE} y={CAR_TOP - 14 * CAR_SCALE} scale={CAR_SCALE}>
        <Car />
      </Placed>
      {Array.from({ length: COLUMNS - 1 }, (_, index) => GRID_X + (index + 1) * CELL).map((x) => (
        <line key={`x${x}`} className="car-picture-unit-grid" x1={x} y1={GRID_Y} x2={x} y2={GRID_Y + ROWS * CELL} />
      ))}
      {Array.from({ length: ROWS - 1 }, (_, index) => GRID_Y + (index + 1) * CELL).map((y) => (
        <line key={`y${y}`} className="car-picture-unit-grid" x1={GRID_X} y1={y} x2={GRID_RIGHT} y2={y} />
      ))}
      <rect className="car-picture-unit" x={GRID_X + 0.5} y={GRID_Y + 0.5} width={COLUMNS * CELL - 1} height={ROWS * CELL - 1} />
      <line className="car-picture-time" x1={ARROW_LEFT} y1={CENTER_Y} x2={ARROW_RIGHT - ARROW_HEAD} y2={CENTER_Y} />
      <path className="car-picture-time-head" d={`M${ARROW_RIGHT} ${CENTER_Y} l-${ARROW_HEAD} -3 v6 Z`} />
      {Array.from({ length: SUMMARY_CELLS }, (_, index) => (
        <rect
          key={index}
          className="car-picture-unit car-picture-summary"
          x={SUMMARY_X + 0.5}
          y={SUMMARY_Y + index * SUMMARY_CELL + 0.5}
          width={SUMMARY_CELL - 1}
          height={SUMMARY_CELL - 1}
        />
      ))}
    </Picture>
  );
}

/**
 * Field choosing how a classifier sums up the patches it cuts each input into before comparing the summary with the
 * prompts, picturing each pooling and marking those the model was trained with.
 */
export function PoolingPicker({ poolings, chosen, isDisabled, onChoose }: PoolingPickerProps): ReactElement {
  return (
    <PicturePicker
      label="Pooling"
      description="The model cuts each input into patches and combines them into one summary to compare with the prompts."
      chosen={chosen}
      options={poolings.map((name) => {
        const pooling = poolingOf(name);
        return {
          value: name,
          title: pooling.title,
          picture: <PoolingDiagram weights={pooling.weights} />,
          isAvailable: true,
          cells: [
            <span
              key="trained"
              className="picture-menu-mark"
              aria-label={pooling.isTrained ? "The model was trained with it" : "The model was not trained with it"}
            >
              {pooling.isTrained ? "✓" : "–"}
            </span>,
          ],
        };
      })}
      columns={["Trained"]}
      isDisabled={isDisabled}
      title="How the patches of each input are combined; the model was trained with the marked one"
      onChoose={onChoose}
    />
  );
}
