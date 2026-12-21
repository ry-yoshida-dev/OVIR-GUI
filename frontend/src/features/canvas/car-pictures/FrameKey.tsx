import type { ReactElement } from "react";
import { ESTIMATED_OPACITY } from "./carShape";
import { Picture } from "./Picture";

interface FrameKeyProps {
  readonly isEstimated: boolean;
}

/** Legend key of an inferred or estimated frame box. */
export function FrameKey({ isEstimated }: FrameKeyProps): ReactElement {
  return (
    <Picture width={14} height={12} isBare>
      <rect className="car-picture-frame-box" x={1.5} y={1.5} width={11} height={9} opacity={isEstimated ? ESTIMATED_OPACITY : 1} />
    </Picture>
  );
}
