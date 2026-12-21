import type { ReactElement } from "react";
import { PictureChecklist } from "@/components/PictureChecklist";
import { Car } from "@/features/canvas/car-pictures/Car";
import { Picture } from "@/features/canvas/car-pictures/Picture";
import { Placed } from "@/features/canvas/car-pictures/Placed";

interface TilingPickerProps {
  /** Increasing grid sizes the pictures are also classified on; empty classifies the whole picture only. */
  readonly gridSizes: readonly number[];
  readonly isDisabled: boolean;
  readonly onChange: (gridSizes: readonly number[]) => void;
}

const GRID_SIZES = [2, 3, 4] as const;
type View = "whole" | `${(typeof GRID_SIZES)[number]}`;

const PADDING = 4;
const PHOTO = { x: PADDING, y: 10, width: 52, height: 38 };
const CENTER_Y = PHOTO.y + PHOTO.height / 2;
/** Room for the arrow from the picture to the model, which stops at the edge of the model. */
const MODEL_GAP = 16;
const STACK_OFFSET = 3;
const MAX_BACK_CARDS = 3;
/** Every view is fitted to one model input, smaller than the picture, as the model shrinks what it is given; the
 * fullest stack of inputs is as high as the picture. */
const INPUT_HEIGHT = PHOTO.height - MAX_BACK_CARDS * STACK_OFFSET;
const INPUT_WIDTH = (INPUT_HEIGHT * PHOTO.width) / PHOTO.height;
const MODEL_X = PHOTO.x + PHOTO.width + MODEL_GAP;
const MODEL_Y = 4;
const INNER_GAP = 8;
const SLOT_X = MODEL_X + INNER_GAP;
const NETWORK_X = SLOT_X + INPUT_WIDTH + MAX_BACK_CARDS * STACK_OFFSET + INNER_GAP;
/** Nodes of each layer of the network inside the model; the tallest layer is about as high as an input. */
const LAYERS = [3, 4, 2];
const NODE_RADIUS = 3;
const NODE_GAP = 9;
const LAYER_GAP = 15;
const NETWORK_WIDTH = 2 * NODE_RADIUS + (LAYERS.length - 1) * LAYER_GAP;
const MODEL_WIDTH = NETWORK_X + NETWORK_WIDTH + INNER_GAP - MODEL_X;
const PICTURE_HEIGHT = PHOTO.y + PHOTO.height + 15;
const MODEL_HEIGHT = PICTURE_HEIGHT - 2 - MODEL_Y;
const PICTURE_WIDTH = MODEL_X + MODEL_WIDTH + PADDING;
const CAPTION_Y = PICTURE_HEIGHT - 5;
const ARROW_HEAD = 4;
const ARROW_SPACE = 2;
/** A small car in the bottom-right corner of the picture, inside the bottom-right tile of every grid; its body spans
 * 13 to 51 across and 14 to 35 down before scaling. */
const CAR_SCALE = 0.2;
const CAR_LEFT = PHOTO.width - 1.5 - 38 * CAR_SCALE;
const CAR_TOP = PHOTO.height - 1.5 - 21 * CAR_SCALE;

function viewOf(gridSize: number): View {
  return String(gridSize) as View;
}

function gridSizeOf(view: View): number {
  return view === "whole" ? 1 : Number(view);
}

/** The workings of the model as a small network of layers of nodes, every node joined to every node of the next layer. */
function Network(): ReactElement {
  const nodes = LAYERS.map((count, layer) =>
    Array.from({ length: count }, (_, index) => ({
      x: NETWORK_X + NODE_RADIUS + layer * LAYER_GAP,
      y: CENTER_Y + (index - (count - 1) / 2) * NODE_GAP,
    })),
  );
  return (
    <g>
      {nodes.slice(1).flatMap((layer, layerIndex) =>
        layer.flatMap((to) =>
          (nodes[layerIndex] ?? []).map((from) => (
            <line key={`${from.x},${from.y}-${to.x},${to.y}`} className="car-picture-model-link" x1={from.x} y1={from.y} x2={to.x} y2={to.y} />
          )),
        ),
      )}
      {nodes.flat().map((node) => (
        <circle key={`${node.x},${node.y}`} className="car-picture-model-node" cx={node.x} cy={node.y} r={NODE_RADIUS} />
      ))}
    </g>
  );
}

interface ArrowProps {
  readonly left: number;
  readonly right: number;
}

/** An arrow along the middle line, from the picture to the model it is given to. */
function Arrow({ left, right }: ArrowProps): ReactElement {
  return (
    <g>
      <line className="car-picture-time" x1={left} y1={CENTER_Y} x2={right - ARROW_HEAD} y2={CENTER_Y} />
      <path className="car-picture-time-head" d={`M${right} ${CENTER_Y} l-${ARROW_HEAD} -3 v6 Z`} />
    </g>
  );
}

interface InputCarProps {
  readonly gridSize: number;
}

/** The car as one input shows it: the bottom-right tile of a grid, or the whole picture, fitted to the input. */
function InputCar({ gridSize }: InputCarProps): ReactElement {
  const zoom = (gridSize * INPUT_WIDTH) / PHOTO.width;
  const tileLeft = PHOTO.width * (1 - 1 / gridSize);
  const tileTop = PHOTO.height * (1 - 1 / gridSize);
  const scale = CAR_SCALE * zoom;
  return (
    <Placed x={(CAR_LEFT - tileLeft) * zoom - 13 * scale} y={(CAR_TOP - tileTop) * zoom - 14 * scale} scale={scale}>
      <Car />
    </Placed>
  );
}

interface ViewDiagramProps {
  readonly view: View;
}

/**
 * How the model is given a picture under one view: beside the picture cut into the grid, the model is a box holding its
 * inputs and its network, with an arrow leading from the picture to the model. Every name sits on one line below what
 * it names. Every tile is an input of the same size, so the tiles are all shaded and the inputs stacked, the one in
 * front being the tile with the car. The small car nearly vanishes in the shrunk whole picture, whereas in a tile it
 * stays big.
 */
function ViewDiagram({ view }: ViewDiagramProps): ReactElement {
  const gridSize = gridSizeOf(view);
  const inputCount = gridSize * gridSize;
  const backCards = Math.min(inputCount - 1, MAX_BACK_CARDS);
  /** The stack is centered on the middle line, as the picture and the network are. */
  const cardY = CENTER_Y - (INPUT_HEIGHT - backCards * STACK_OFFSET) / 2;
  const fractions = Array.from({ length: gridSize - 1 }, (_, index) => (index + 1) / gridSize);
  return (
    <Picture width={PICTURE_WIDTH} height={PICTURE_HEIGHT}>
      <rect className="car-picture-model" x={MODEL_X + 0.5} y={MODEL_Y + 0.5} width={MODEL_WIDTH - 1} height={MODEL_HEIGHT - 1} />
      <g transform={`translate(${PHOTO.x} ${PHOTO.y})`}>
        <rect className="car-picture-frame" x={0.5} y={0.5} width={PHOTO.width - 1} height={PHOTO.height - 1} />
        {gridSize > 1 && <rect className="car-picture-unit-hit faint" x={0} y={0} width={PHOTO.width} height={PHOTO.height} />}
        <rect
          className="car-picture-unit-hit"
          x={PHOTO.width * (1 - 1 / gridSize)}
          y={PHOTO.height * (1 - 1 / gridSize)}
          width={PHOTO.width / gridSize}
          height={PHOTO.height / gridSize}
        />
        <Placed x={CAR_LEFT - 13 * CAR_SCALE} y={CAR_TOP - 14 * CAR_SCALE} scale={CAR_SCALE}>
          <Car />
        </Placed>
        {fractions.map((fraction) => (
          <g key={fraction}>
            <line className="car-picture-unit-grid" x1={PHOTO.width * fraction} y1={0} x2={PHOTO.width * fraction} y2={PHOTO.height} />
            <line className="car-picture-unit-grid" x1={0} y1={PHOTO.height * fraction} x2={PHOTO.width} y2={PHOTO.height * fraction} />
          </g>
        ))}
      </g>
      <text className="car-picture-caption" x={PHOTO.x + PHOTO.width / 2} y={CAPTION_Y}>
        Picture
      </text>
      {Array.from({ length: backCards }, (_, index) => backCards - index).map((depth) => (
        <rect
          key={depth}
          className="car-picture-unit car-picture-card"
          x={SLOT_X + depth * STACK_OFFSET + 0.5}
          y={cardY - depth * STACK_OFFSET + 0.5}
          width={INPUT_WIDTH - 1}
          height={INPUT_HEIGHT - 1}
        />
      ))}
      <g transform={`translate(${SLOT_X} ${cardY})`}>
        <rect className="car-picture-unit car-picture-card" x={0.5} y={0.5} width={INPUT_WIDTH - 1} height={INPUT_HEIGHT - 1} />
        <InputCar gridSize={gridSize} />
      </g>
      <text className="car-picture-caption" x={SLOT_X + INPUT_WIDTH / 2} y={CAPTION_Y}>
        {`Input ×${inputCount}`}
      </text>
      <text className="car-picture-caption" x={NETWORK_X + NETWORK_WIDTH / 2} y={CAPTION_Y}>
        Model
      </text>
      <Arrow left={PHOTO.x + PHOTO.width + ARROW_SPACE} right={MODEL_X - ARROW_SPACE} />
      <Network />
    </Picture>
  );
}

function summaryOf(gridSizes: readonly number[]): string {
  if (gridSizes.length === 0) return "Whole picture only";
  return `Whole + ${gridSizes.map((size) => `${size}×${size}`).join(" + ")} tiles`;
}

/**
 * Field choosing the grids a classifier also looks at besides the whole picture, any number of them, so that objects
 * of different sizes each fill a tile of one grid. One diagram above the options shows how the option pointed at is
 * given to the model.
 */
export function TilingPicker({ gridSizes, isDisabled, onChange }: TilingPickerProps): ReactElement {
  return (
    <PictureChecklist<View>
      label="Tiling"
      description="The model shrinks each input, so small objects get lost. Tiles go in as inputs of their own."
      preview={(view) => <ViewDiagram view={view} />}
      options={[
        { value: "whole", title: "Whole picture", isAvailable: false, note: "Always" },
        ...GRID_SIZES.map((size) => ({ value: viewOf(size), title: `${size}×${size} tiles`, isAvailable: true })),
      ]}
      chosen={["whole", ...gridSizes.map(viewOf)]}
      summary={summaryOf(gridSizes)}
      isDisabled={isDisabled}
      title="Also classify overlapping tiles of each picture, so small objects count; several grids catch objects of several sizes"
      onChange={(views) => onChange(views.filter((view) => view !== "whole").map(Number))}
    />
  );
}
