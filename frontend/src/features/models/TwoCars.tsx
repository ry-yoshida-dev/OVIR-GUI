import type { ReactNode } from "react";
import { Car } from "@/features/canvas/car-pictures/Car";
import { Placed } from "@/features/canvas/car-pictures/Placed";

interface TwoCarsProps {
  /** What is drawn over the left and the right car, such as its mask. */
  readonly masks: readonly [ReactNode, ReactNode];
}

const LEFT_CAR = { x: -4.8, y: 9, scale: 0.6 };
const RIGHT_CAR = { x: 30.4, y: 9, scale: 0.6 };

/**
 * Two cars side by side, each with what is drawn over it, for the pictures of the segmentation targets.
 */
export function TwoCars({ masks }: TwoCarsProps): ReactNode {
  return (
    <>
      <Placed {...LEFT_CAR}>
        <Car />
        {masks[0]}
      </Placed>
      <Placed {...RIGHT_CAR}>
        <Car />
        {masks[1]}
      </Placed>
    </>
  );
}
