import { type ReactNode, useEffect, useState } from "react";
import { api } from "@/api/client";
import type { ClassDrawing } from "@/api/types";
import { NEGATIVE_COLOR, POSITIVE_COLOR } from "@/features/picture-prompts/PromptOverlay";

interface DrawingThumbnailProps {
  readonly drawing: ClassDrawing;
  readonly color: string;
}

interface NaturalSize {
  readonly width: number;
  readonly height: number;
}

const THUMBNAIL_WIDTH = 34;
const THUMBNAIL_HEIGHT = 26;
const POINT_RADIUS = 2.4;
const STROKE_WIDTH = 1.4;

function pictureUrlOf(drawing: ClassDrawing): string {
  return drawing.frame === null ? api.imageUrl(drawing.path, null) : api.frameUrl(drawing.path, drawing.frame, null);
}

/** Size of a loaded picture; null without a URL and until it is loaded. */
function useNaturalSize(url: string | null): NaturalSize | null {
  const [size, setSize] = useState<(NaturalSize & { readonly url: string }) | null>(null);
  useEffect(() => {
    if (url === null) return;
    const image = new Image();
    image.onload = () => setSize({ url, width: image.naturalWidth, height: image.naturalHeight });
    image.src = url;
    return () => {
      image.onload = null;
    };
  }, [url]);
  return size !== null && size.url === url ? size : null;
}

/**
 * The picture of a drawing, reduced to a row's thumbnail, with its points and boxes drawn over it.
 */
export function DrawingThumbnail({ drawing, color }: DrawingThumbnailProps): ReactNode {
  const url = pictureUrlOf(drawing);
  const { width, height } = drawing;
  const pictureSize = width === null || height === null ? null : { width, height };
  const naturalSize = useNaturalSize(pictureSize === null ? url : null);
  // The preview may be reduced, while the drawing is in pixels of the picture itself.
  const size = pictureSize ?? naturalSize;
  if (size === null) return <span className="thumb" />;
  const unit = 1 / Math.max(THUMBNAIL_WIDTH / size.width, THUMBNAIL_HEIGHT / size.height);
  const boxOf = ([left, top, right, bottom]: [number, number, number, number], stroke: string, key: string) => (
    <rect
      key={key}
      x={left}
      y={top}
      width={right - left}
      height={bottom - top}
      fill="none"
      stroke={stroke}
      strokeWidth={STROKE_WIDTH * unit}
    />
  );
  const pointOf = ([x, y]: [number, number], fill: string, key: string) => (
    <circle key={key} cx={x} cy={y} r={POINT_RADIUS * unit} fill={fill} stroke="#ffffff" strokeWidth={0.8 * unit} />
  );
  return (
    <svg className="thumb" viewBox={`0 0 ${size.width} ${size.height}`} preserveAspectRatio="xMidYMid slice">
      <image href={url} width={size.width} height={size.height} preserveAspectRatio="none" />
      {drawing.kind === "exemplar" ? (
        drawing.boxes.map((entry) =>
          boxOf(entry.box, entry.is_positive ? POSITIVE_COLOR : NEGATIVE_COLOR, `box-${entry.exemplar_id}`),
        )
      ) : (
        <>
          {drawing.box !== null && boxOf(drawing.box, color, "box")}
          {drawing.positive_points.map((point, index) => pointOf(point, POSITIVE_COLOR, `positive-${index}`))}
          {drawing.negative_points.map((point, index) => pointOf(point, NEGATIVE_COLOR, `negative-${index}`))}
        </>
      )}
    </svg>
  );
}
