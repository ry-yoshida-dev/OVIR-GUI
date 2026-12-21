import type { ReactElement, ReactNode } from "react";

interface PlacedProps {
  readonly x: number;
  readonly y: number;
  readonly scale: number;
  readonly children: ReactNode;
}

/** Places a car-sized drawing at an offset and scale, e.g. to put two cars side by side. */
export function Placed({ x, y, scale, children }: PlacedProps): ReactElement {
  return <g transform={`translate(${x} ${y}) scale(${scale})`}>{children}</g>;
}
