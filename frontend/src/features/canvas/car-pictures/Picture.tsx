import type { ReactElement, ReactNode } from "react";

interface PictureProps {
  readonly children: ReactNode;
  readonly width?: number;
  readonly height?: number;
  readonly isBare?: boolean;
}

/** A picture on a white ground with a thin border; a bare one has neither, e.g. a legend key or a strip of frames. */
export function Picture({ children, width = 64, height = 40, isBare = false }: PictureProps): ReactElement {
  return (
    <svg className={`car-picture${isBare ? " bare" : ""}`} width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      {children}
    </svg>
  );
}
