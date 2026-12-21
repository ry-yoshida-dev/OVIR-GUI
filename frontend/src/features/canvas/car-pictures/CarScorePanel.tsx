import type { ReactElement } from "react";

/** Small panel of score bars in the corner of the picture. */
export function CarScorePanel(): ReactElement {
  return (
    <g>
      <rect className="car-picture-panel" x={42} y={4} width={19} height={17} rx={2} />
      <rect className="car-picture-bar" x={44} y={7} width={14} height={3} />
      <rect className="car-picture-bar" x={44} y={12} width={8} height={3} opacity={0.6} />
      <rect className="car-picture-bar" x={44} y={17} width={4} height={2} opacity={0.4} />
    </g>
  );
}
