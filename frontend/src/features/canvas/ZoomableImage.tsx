import { type ReactElement,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState, } from "react";
import type { Box } from "@/api/types";
import type { AnchoredContent } from "./viewerDrawing";
import type { ShownPicture } from "@/domain/annotatedSnapshot";
import { clamp } from "@/domain/numbers";
import type { PaintedLayer, PaintedTarget, PictureView } from "@/domain/pictureFindingPainter";

type View = PictureView;

interface DeviceSize {
  readonly width: number;
  readonly height: number;
}

interface ZoomableImageProps {
  readonly src: string;
  readonly fitKey?: string;
  readonly width: number;
  readonly height: number;
  readonly children?: (scale: number) => ReactNode;
  // Drawn on a canvas between the picture and the children; its findings are chosen by clicking them.
  readonly painted?: PaintedLayer | null;
  readonly onFindingClick?: (index: number) => void;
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
  painted = null,
  onFindingClick,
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
}: ZoomableImageProps): ReactElement {
  const container = useRef<HTMLDivElement>(null);
  const overlay = useRef<SVGGElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const picture = useRef<SVGSVGElement>(null);
  const [view, setView] = useState<View>({ scale: 1, x: 0, y: 0 });
  const [deviceSize, setDeviceSize] = useState<DeviceSize | null>(null);
  const [isPanning, setIsPanning] = useState(false);
  const [isOverFinding, setIsOverFinding] = useState(false);
  const [draft, setDraft] = useState<Box | null>(null);
  const [loadedViewKey, setLoadedViewKey] = useState<string | null>(null);
  const isUserZoomed = useRef(false);
  const gesture = useRef<
    | { kind: "pan"; startX: number; startY: number; view: View; hasMoved: boolean; isPictureClick: boolean }
    | { kind: "draw"; start: [number, number]; isInverted: boolean; isPictureClick: boolean }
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

  // Device pixels the canvas covers, so that it is painted sharp at any device pixel ratio.
  const isPainted = painted !== null;
  useEffect(() => {
    const element = canvas.current;
    if (element === null) return;
    const observer = new ResizeObserver((entries) => {
      const entry = entries[entries.length - 1];
      const devicePixels = entry?.devicePixelContentBoxSize?.[0];
      const ratio = window.devicePixelRatio || 1;
      const bounds = element.getBoundingClientRect();
      const estimated = { width: Math.round(bounds.width * ratio), height: Math.round(bounds.height * ratio) };
      // The reported device size is exact, but emulated pixel ratios can leave it at CSS pixels.
      const isReportedSize =
        devicePixels !== undefined &&
        Math.abs(devicePixels.inlineSize - estimated.width) <= 1 &&
        Math.abs(devicePixels.blockSize - estimated.height) <= 1;
      setDeviceSize(
        isReportedSize ? { width: devicePixels.inlineSize, height: devicePixels.blockSize } : estimated,
      );
    });
    try {
      observer.observe(element, { box: "device-pixel-content-box" });
    } catch {
      observer.observe(element);
    }
    return () => observer.disconnect();
  }, [isPainted]);

  useLayoutEffect(() => {
    const element = canvas.current;
    if (element === null || deviceSize === null) return;
    if (element.width !== deviceSize.width) element.width = deviceSize.width;
    if (element.height !== deviceSize.height) element.height = deviceSize.height;
    const context = element.getContext("2d");
    if (context === null) return;
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.clearRect(0, 0, element.width, element.height);
    const cssWidth = element.clientWidth;
    const cssHeight = element.clientHeight;
    if (painted === null || !isLoaded || cssWidth <= 0 || cssHeight <= 0) return;
    context.setTransform(element.width / cssWidth, 0, 0, element.height / cssHeight, 0, 0);
    painted.paint(context, view, { width: cssWidth, height: cssHeight });
  }, [painted, view, deviceSize, isLoaded]);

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
      isLoaded && element !== null ? { src, overlay: element, painted, width, height, scale: view.scale } : null;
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

  // Findings lie under everything but the picture, so only pointers that reach the picture can reach them.
  const targetAt = (event: React.PointerEvent<HTMLDivElement>): PaintedTarget => {
    const isOnPicture = event.target instanceof Node && picture.current?.contains(event.target) === true;
    if (painted === null || !isLoaded || !isOnPicture) return { kind: "none" };
    const bounds = container.current?.getBoundingClientRect();
    return painted.targetAt([event.clientX - (bounds?.left ?? 0), event.clientY - (bounds?.top ?? 0)], view);
  };

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    const target = targetAt(event);
    if (target.kind === "finding" && event.button === 0 && !event.shiftKey) {
      onFindingClick?.(target.index);
      return;
    }
    container.current?.focus();
    if (event.button === 1 || (event.button === 0 && (!isDrawing || event.shiftKey || event.altKey))) {
      gesture.current = {
        kind: "pan",
        startX: event.clientX,
        startY: event.clientY,
        view,
        hasMoved: false,
        isPictureClick: event.button === 0 && event.target instanceof SVGImageElement && target.kind === "none",
      };
      setIsPanning(true);
      event.currentTarget.setPointerCapture(event.pointerId);
      return;
    }
    if (event.button === 0 && isDrawing) {
      const start = toImage(event.clientX, event.clientY);
      const isInverted = event.ctrlKey || event.metaKey;
      const isPictureClick = event.target instanceof SVGImageElement && target.kind === "none";
      gesture.current = { kind: "draw", start, isInverted, isPictureClick };
      setDraft([start[0], start[1], start[0], start[1]]);
      event.currentTarget.setPointerCapture(event.pointerId);
    }
  };

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    const current = gesture.current;
    if (current === null) {
      setIsOverFinding(targetAt(event).kind === "finding");
      return;
    }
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
      } else if (onPointClicked !== undefined) {
        onPointClicked(current.start, current.isInverted, view.scale);
      } else if (current.isPictureClick) {
        // A tool drawing boxes only takes a click on the bare picture as one there, to let the chosen drawing go.
        onBackgroundClick?.();
        onEmptyClick?.();
      }
    }
  };

  const transform = `translate(${view.x} ${view.y}) scale(${view.scale})`;
  return (
    <div
      ref={container}
      className={`viewer${isPanning ? " panning" : ""}${isDrawing && !isPanning ? " drawing" : ""}${isOverFinding && !isPanning ? " over-finding" : ""}`}
      tabIndex={0}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerCancel={cancelGesture}
      onPointerLeave={() => setIsOverFinding(false)}
      onDoubleClick={isDrawing ? undefined : fit}
      onKeyDown={(event) => {
        if (event.key === "Escape" && gesture.current?.kind === "draw") {
          event.stopPropagation();
          cancelGesture();
        } else onKeyDown?.(event);
      }}
    >
      <svg ref={picture}>
        <g transform={transform}>
          <image
            href={src}
            width={width}
            height={height}
            preserveAspectRatio="none"
            onLoad={() => setLoadedViewKey(viewKey)}
            style={{ imageRendering: view.scale > 3 ? "pixelated" : "auto" }}
          />
        </g>
      </svg>
      {painted !== null && <canvas ref={canvas} className="viewer-layer" />}
      <svg className="viewer-layer">
        <g transform={transform} className="viewer-overlay">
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
