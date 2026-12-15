import {
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import type { Box } from "@/api/types";
import type { AnchoredContent } from "./viewerDrawing";
import type { ShownPicture } from "@/domain/annotatedSnapshot";
import { clamp } from "@/domain/numbers";

interface View {
  scale: number;
  x: number;
  y: number;
}

interface ZoomableImageProps {
  readonly src: string;
  readonly fitKey?: string;
  readonly width: number;
  readonly height: number;
  readonly children?: (scale: number) => ReactNode;
  readonly isDrawing?: boolean;
  readonly drawColor?: string;
  readonly onDrawn?: (box: Box, isInverted: boolean) => void;
  readonly onPointClicked?: (point: [number, number], isInverted: boolean, scale: number) => void;
  readonly onKeyDown?: (event: KeyboardEvent<HTMLDivElement>) => void;
  // Both are called when a click without dragging starts on the bare picture, i.e. not on a result or a drawing.
  readonly onBackgroundClick?: () => void;
  readonly onEmptyClick?: () => void;
  readonly hud?: ReactNode;
  readonly banner?: ReactNode;
  readonly anchored?: AnchoredContent | null;
  readonly shownPictureRef?: RefObject<ShownPicture | null>;
}

// Shorter side of a drag, in screen pixels, below which it counts as a click.
const MIN_DRAWN_SIDE = 3;
const FIT_MARGIN = 0.96;

/**
 * Picture that can be zoomed, panned and drawn on, with an overlay in picture coordinates.
 */
export function ZoomableImage({
  src,
  fitKey,
  width,
  height,
  children,
  isDrawing = false,
  drawColor = "#ffcc00",
  onDrawn,
  onPointClicked,
  onKeyDown,
  onBackgroundClick,
  onEmptyClick,
  hud,
  banner = null,
  anchored = null,
  shownPictureRef,
}: ZoomableImageProps) {
  const container = useRef<HTMLDivElement>(null);
  const overlay = useRef<SVGGElement>(null);
  const [view, setView] = useState<View>({ scale: 1, x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const [draft, setDraft] = useState<Box | null>(null);
  const [loadedViewKey, setLoadedViewKey] = useState<string | null>(null);
  const isUserZoomed = useRef(false);
  const gesture = useRef<
    | { kind: "pan"; startX: number; startY: number; view: View; hasMoved: boolean; isPictureClick: boolean }
    | { kind: "draw"; start: [number, number]; isInverted: boolean }
    | null
  >(null);

  const fit = useCallback(() => {
    const element = container.current;
    if (element === null || width <= 0 || height <= 0) return;
    const bounds = element.getBoundingClientRect();
    const scale = Math.min(bounds.width / width, bounds.height / height) * FIT_MARGIN;
    setView({ scale, x: (bounds.width - width * scale) / 2, y: (bounds.height - height * scale) / 2 });
    isUserZoomed.current = false;
  }, [width, height]);

  const viewKey = fitKey ?? src;
  const isLoaded = loadedViewKey === viewKey;

  useLayoutEffect(() => {
    fit();
  }, [fit, viewKey]);

  useEffect(() => {
    const element = container.current;
    if (element === null) return;
    const observer = new ResizeObserver(() => {
      if (!isUserZoomed.current) fit();
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [fit]);

  useEffect(() => {
    const element = container.current;
    if (element === null) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      const bounds = element.getBoundingClientRect();
      const pointerX = event.clientX - bounds.left;
      const pointerY = event.clientY - bounds.top;
      const factor = Math.exp(-event.deltaY * (event.ctrlKey ? 0.01 : 0.0015));
      setView((current) => {
        const scale = clamp(current.scale * factor, 0.02, 64);
        const ratio = scale / current.scale;
        return { scale, x: pointerX - (pointerX - current.x) * ratio, y: pointerY - (pointerY - current.y) * ratio };
      });
      isUserZoomed.current = true;
    };
    element.addEventListener("wheel", onWheel, { passive: false });
    return () => element.removeEventListener("wheel", onWheel);
  }, []);

  useEffect(() => {
    if (shownPictureRef === undefined) return;
    const element = overlay.current;
    shownPictureRef.current =
      isLoaded && element !== null ? { src, overlay: element, width, height, scale: view.scale } : null;
  });

  useEffect(() => {
    if (shownPictureRef === undefined) return;
    return () => {
      shownPictureRef.current = null;
    };
  }, [shownPictureRef]);

  const toImage = (clientX: number, clientY: number): [number, number] => {
    const bounds = container.current?.getBoundingClientRect();
    const left = bounds?.left ?? 0;
    const top = bounds?.top ?? 0;
    const x = (clientX - left - view.x) / view.scale;
    const y = (clientY - top - view.y) / view.scale;
    return [clamp(x, 0, width), clamp(y, 0, height)];
  };

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    container.current?.focus();
    if (event.button === 1 || (event.button === 0 && (!isDrawing || event.shiftKey || event.altKey))) {
      gesture.current = {
        kind: "pan",
        startX: event.clientX,
        startY: event.clientY,
        view,
        hasMoved: false,
        isPictureClick: event.button === 0 && event.target instanceof SVGImageElement,
      };
      setIsPanning(true);
      event.currentTarget.setPointerCapture(event.pointerId);
      return;
    }
    if (event.button === 0 && isDrawing) {
      const start = toImage(event.clientX, event.clientY);
      const isInverted = event.ctrlKey || event.metaKey;
      gesture.current = { kind: "draw", start, isInverted };
      setDraft([start[0], start[1], start[0], start[1]]);
      event.currentTarget.setPointerCapture(event.pointerId);
    }
  };

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    const current = gesture.current;
    if (current === null) return;
    if (current.kind === "pan") {
      const deltaX = event.clientX - current.startX;
      const deltaY = event.clientY - current.startY;
      if (Math.abs(deltaX) + Math.abs(deltaY) > 3) current.hasMoved = true;
      setView({ scale: current.view.scale, x: current.view.x + deltaX, y: current.view.y + deltaY });
      isUserZoomed.current = true;
      return;
    }
    const point = toImage(event.clientX, event.clientY);
    setDraft([current.start[0], current.start[1], point[0], point[1]]);
  };

  const cancelGesture = () => {
    gesture.current = null;
    setIsPanning(false);
    setDraft(null);
  };

  const onPointerUp = () => {
    const current = gesture.current;
    gesture.current = null;
    setIsPanning(false);
    if (current?.kind === "pan" && !current.hasMoved && current.isPictureClick) {
      onBackgroundClick?.();
      onEmptyClick?.();
    }
    if (current?.kind === "draw" && draft !== null) {
      const box: Box = [
        Math.min(draft[0], draft[2]),
        Math.min(draft[1], draft[3]),
        Math.max(draft[0], draft[2]),
        Math.max(draft[1], draft[3]),
      ];
      setDraft(null);
      // Turning the tool off during the drag takes the drawing back.
      if (!isDrawing) return;
      const shorterSide = Math.min(box[2] - box[0], box[3] - box[1]) * view.scale;
      if (shorterSide >= MIN_DRAWN_SIDE) {
        onDrawn?.(box, current.isInverted);
      } else {
        onPointClicked?.(current.start, current.isInverted, view.scale);
      }
    }
  };

  return (
    <div
      ref={container}
      className={`viewer${isPanning ? " panning" : ""}${isDrawing && !isPanning ? " drawing" : ""}`}
      tabIndex={0}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={cancelGesture}
      onDoubleClick={isDrawing ? undefined : fit}
      onKeyDown={(event) => {
        if (event.key === "Escape" && gesture.current?.kind === "draw") {
          event.stopPropagation();
          cancelGesture();
        } else onKeyDown?.(event);
      }}
    >
      <svg>
        <g transform={`translate(${view.x} ${view.y}) scale(${view.scale})`}>
          <image
            href={src}
            width={width}
            height={height}
            preserveAspectRatio="none"
            onLoad={() => setLoadedViewKey(viewKey)}
            style={{ imageRendering: view.scale > 3 ? "pixelated" : "auto" }}
          />
          <g ref={overlay}>{isLoaded && children?.(view.scale)}</g>
          {draft !== null && isDrawing && (
            <rect
              x={Math.min(draft[0], draft[2])}
              y={Math.min(draft[1], draft[3])}
              width={Math.abs(draft[2] - draft[0])}
              height={Math.abs(draft[3] - draft[1])}
              fill="none"
              stroke={drawColor}
              strokeWidth={2}
              strokeDasharray="6 3"
              vectorEffect="non-scaling-stroke"
            />
          )}
        </g>
      </svg>
      {banner !== null && <div className="viewer-banner">{banner}</div>}
      {anchored !== null && isLoaded && (
        <div
          className="viewer-anchored"
          style={{ left: view.x + anchored.point[0] * view.scale, top: view.y + anchored.point[1] * view.scale }}
          onPointerDown={(event) => event.stopPropagation()}
          onDoubleClick={(event) => event.stopPropagation()}
        >
          {anchored.content}
        </div>
      )}
      <div className="viewer-hud">
        {Math.round(view.scale * 100)}%{hud}
      </div>
    </div>
  );
}
