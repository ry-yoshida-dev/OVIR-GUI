export type BelowMinimumStyle = "dim" | "hide";

export const BELOW_MINIMUM_OPACITY = 0.3;

export interface DisplayOptions {
  readonly isLabelShown: boolean;
  readonly isConfidenceShown: boolean;
  readonly isRejectedShown: boolean;
  readonly isComparedShown: boolean;
  readonly lineWidth: number;
  readonly isFilled: boolean;
  readonly isMaskShown: boolean;
  readonly isMaskBoxShown: boolean;
  readonly maskOpacity: number;
  readonly isScorePanelShown: boolean;
  readonly isInterpolated: boolean;
  readonly belowMinimum: BelowMinimumStyle;
}

export const DEFAULT_DISPLAY_OPTIONS: DisplayOptions = {
  isLabelShown: true,
  isConfidenceShown: true,
  isRejectedShown: true,
  isComparedShown: true,
  lineWidth: 2,
  isFilled: false,
  isMaskShown: true,
  isMaskBoxShown: false,
  maskOpacity: 0.45,
  isScorePanelShown: true,
  isInterpolated: true,
  belowMinimum: "hide",
};

export function textColorOn(background: string): string {
  const value = Number.parseInt(background.slice(1), 16);
  const red = (value >> 16) & 255;
  const green = (value >> 8) & 255;
  const blue = value & 255;
  return (0.299 * red + 0.587 * green + 0.114 * blue) / 255 > 0.6
    ? "#000000"
    : "#ffffff";
}
