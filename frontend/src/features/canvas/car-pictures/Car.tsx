import type { ReactElement } from "react";
import { CAR_BODY, CAR_WINDOW, WHEEL_RADIUS, WHEEL_XS, WHEEL_Y } from "./carShape";

/** The car itself: body, window and wheels. */
export function Car(): ReactElement {
  return (
    <>
      <path className="car-picture-car" d={CAR_BODY} />
      <path className="car-picture-car-window" d={CAR_WINDOW} />
      {WHEEL_XS.map((x) => (
        <circle key={x} className="car-picture-car-wheel" cx={x} cy={WHEEL_Y} r={WHEEL_RADIUS} />
      ))}
    </>
  );
}
