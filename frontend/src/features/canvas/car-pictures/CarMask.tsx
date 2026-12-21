import type { ReactElement } from "react";
import { CAR_BODY, WHEEL_RADIUS, WHEEL_XS, WHEEL_Y } from "./carShape";

export type CarMaskTone = "finding" | "second" | "third";

interface CarMaskProps {
  readonly tone?: CarMaskTone;
}

/** Mask over the car; `tone` sets it apart from other masks of the same picture. */
export function CarMask({ tone = "finding" }: CarMaskProps): ReactElement {
  return (
    <g className={`car-picture-mask ${tone}`}>
      <path d={CAR_BODY} />
      {WHEEL_XS.map((x) => (
        <circle key={x} cx={x} cy={WHEEL_Y} r={WHEEL_RADIUS} />
      ))}
    </g>
  );
}
