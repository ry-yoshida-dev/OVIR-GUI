import type { ReactElement } from "react";
import type { Look } from "./carShape";

interface CarBoxProps extends Look {
  readonly x?: number;
  readonly y?: number;
  readonly width?: number;
  readonly height?: number;
  readonly isFilled?: boolean;
  readonly isDashed?: boolean;
}

/** Box of a finding, by default around the car. */
export function CarBox({
  x = 9,
  y = 12,
  width = 46,
  height = 25,
  isFilled = false,
  isDashed = false,
  isCompared = false,
  opacity = 1,
}: CarBoxProps): ReactElement {
  const className = `car-picture-box${isFilled ? " filled" : ""}${isDashed ? " dashed" : ""}${isCompared ? " compared" : ""}`;
  return <rect className={className} x={x} y={y} width={width} height={height} opacity={opacity} />;
}
