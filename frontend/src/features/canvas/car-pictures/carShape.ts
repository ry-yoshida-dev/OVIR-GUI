/** Outline of the car body in the 64 × 40 picture, shared by the car and its mask. */
export const CAR_BODY =
  "M13 31 L13 24 Q13 22 15 22 L20 21 L25 15 Q26 14 28 14 L38 14 Q40 14 41 15 L46 21 L50 22 Q51 22 51 24 L51 31 Z";
export const CAR_WINDOW = "M27 16 L38 16 L42.5 21 L22.5 21 Z";
export const WHEEL_XS: readonly number[] = [21, 43];
export const WHEEL_Y = 31;
export const WHEEL_RADIUS = 4;
/** Opacity of a frame whose finding is estimated rather than inferred. */
export const ESTIMATED_OPACITY = 0.35;

/** How a drawn finding looks: a compared model's colour and its opacity. */
export interface Look {
  readonly isCompared?: boolean;
  readonly opacity?: number;
}
