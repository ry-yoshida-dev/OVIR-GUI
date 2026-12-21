import type { ReactElement } from "react";
import { Car } from "@/features/canvas/car-pictures/Car";
import { CarBox } from "@/features/canvas/car-pictures/CarBox";
import { Picture } from "@/features/canvas/car-pictures/Picture";
import { Placed } from "@/features/canvas/car-pictures/Placed";

interface CropMarginFigureProps {
  readonly marginPercent: number;
}

const WIDTH = 112;
const HEIGHT = 76;
const CAR_SCALE = 1.2;
// The car body spans 13 to 51 across and 14 to 35 down before scaling.
const BOX_WIDTH = 38 * CAR_SCALE + 4;
const BOX_HEIGHT = 21 * CAR_SCALE + 4;
const BOX_X = (WIDTH - BOX_WIDTH) / 2;
const BOX_Y = (HEIGHT - BOX_HEIGHT) / 2;

/**
 * A picture of a car with its box, dimmed outside the crop that the margin widens the box to; the crop stops at the
 * picture's edges.
 */
export function CropMarginFigure({ marginPercent }: CropMarginFigureProps): ReactElement {
  const marginX = (BOX_WIDTH * marginPercent) / 100;
  const marginY = (BOX_HEIGHT * marginPercent) / 100;
  const left = Math.max(0, BOX_X - marginX);
  const top = Math.max(0, BOX_Y - marginY);
  const right = Math.min(WIDTH, BOX_X + BOX_WIDTH + marginX);
  const bottom = Math.min(HEIGHT, BOX_Y + BOX_HEIGHT + marginY);
  return (
    <span role="img" aria-label={`Crop with a ${marginPercent}% margin around the box`}>
      <Picture width={WIDTH} height={HEIGHT}>
        <Placed x={BOX_X + 2 - 13 * CAR_SCALE} y={BOX_Y + 2 - 14 * CAR_SCALE} scale={CAR_SCALE}>
          <Car />
        </Placed>
        <CarBox x={BOX_X} y={BOX_Y} width={BOX_WIDTH} height={BOX_HEIGHT} />
        <path
          className="crop-figure-outside"
          fillRule="evenodd"
          d={`M0 0 H${WIDTH} V${HEIGHT} H0 Z M${left} ${top} V${bottom} H${right} V${top} Z`}
        />
        <rect className="crop-figure-crop" x={left + 0.75} y={top + 0.75} width={right - left - 1.5} height={bottom - top - 1.5} />
      </Picture>
    </span>
  );
}
