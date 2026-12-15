import type { ReactNode } from "react";
import type { Box, PictureKey } from "@/api/types";

/**
 * Content shown at a point of the picture, kept at the same screen size while zooming.
 */
export interface AnchoredContent {
  readonly point: [number, number];
  readonly content: ReactNode;
}

export interface ViewerDrawing {
  // Picture the drawings are saved to; the server can lag behind the frame shown while a video is scrubbed.
  readonly picture: PictureKey | null;
  readonly color: string;
  readonly isDrawing: boolean;
  readonly onBox: (box: Box, isInverted: boolean) => void;
  readonly onPoint: ((point: [number, number], isInverted: boolean, scale: number) => void) | null;
  // Called on a click on the bare picture, to let the chosen drawing go.
  readonly onEmptyClick: () => void;
  readonly overlay: (scale: number) => ReactNode;
  readonly hint: ReactNode | null;
  readonly anchored: AnchoredContent | null;
}
