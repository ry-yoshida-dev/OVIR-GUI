import type { ReactNode } from "react";

const CAR_BODY =
  "M13 31 L13 24 Q13 22 15 22 L20 21 L25 15 Q26 14 28 14 L38 14 Q40 14 41 15 L46 21 L50 22 Q51 22 51 24 L51 31 Z";
const CAR_WINDOW = "M27 16 L38 16 L42.5 21 L22.5 21 Z";
const WHEELS = [21, 43];
const WHEEL_Y = 31;
const WHEEL_RADIUS = 4;
const TAG_HEIGHT = 9;
const TAG_CHARACTER_WIDTH = 4.5;
const TAG_PADDING = 2.5;

interface Area {
  readonly x?: number;
  readonly y?: number;
  readonly width?: number;
  readonly height?: number;
}

interface Look {
  readonly isCompared?: boolean;
  readonly opacity?: number;
}

/** A picture on a white ground with a thin border; a bare one has neither, e.g. a legend key or a strip of frames. */
export function Picture({
  children,
  width = 64,
  height = 40,
  isBare = false,
}: {
  readonly children: ReactNode;
  readonly width?: number;
  readonly height?: number;
  readonly isBare?: boolean;
}) {
  return (
    <svg className={`car-picture${isBare ? " bare" : ""}`} width={width} height={height} viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      {children}
    </svg>
  );
}

/** Places a car-sized drawing at an offset and scale, e.g. to put two cars side by side. */
export function Placed({ x, y, scale, children }: { readonly x: number; readonly y: number; readonly scale: number; readonly children: ReactNode }) {
  return <g transform={`translate(${x} ${y}) scale(${scale})`}>{children}</g>;
}

export function Car() {
  return (
    <>
      <path className="car-picture-car" d={CAR_BODY} />
      <path className="car-picture-car-window" d={CAR_WINDOW} />
      {WHEELS.map((x) => (
        <circle key={x} className="car-picture-car-wheel" cx={x} cy={WHEEL_Y} r={WHEEL_RADIUS} />
      ))}
    </>
  );
}

/** Mask over the car; `tone` sets it apart from other masks of the same picture. */
export function CarMask({ tone = "finding" }: { readonly tone?: "finding" | "second" | "third" }) {
  return (
    <g className={`car-picture-mask ${tone}`}>
      <path d={CAR_BODY} />
      {WHEELS.map((x) => (
        <circle key={x} cx={x} cy={WHEEL_Y} r={WHEEL_RADIUS} />
      ))}
    </g>
  );
}

export function Box({
  x = 9,
  y = 12,
  width = 46,
  height = 25,
  isFilled = false,
  isDashed = false,
  isCompared = false,
  opacity = 1,
}: Area & Look & { readonly isFilled?: boolean; readonly isDashed?: boolean }) {
  const className = `car-picture-box${isFilled ? " filled" : ""}${isDashed ? " dashed" : ""}${isCompared ? " compared" : ""}`;
  return <rect className={className} x={x} y={y} width={width} height={height} opacity={opacity} />;
}

export function Tag({ text, x = 9, y = 3, isCompared = false, opacity = 1 }: { readonly text: string; readonly x?: number; readonly y?: number } & Look) {
  if (text === "") return null;
  return (
    <g opacity={opacity}>
      <rect
        className={`car-picture-tag${isCompared ? " compared" : ""}`}
        x={x}
        y={y}
        width={text.length * TAG_CHARACTER_WIDTH + TAG_PADDING * 2}
        height={TAG_HEIGHT}
      />
      <text className="car-picture-tag-text" x={x + TAG_PADDING} y={y + TAG_HEIGHT - 2}>
        {text}
      </text>
    </g>
  );
}

export function ScorePanel() {
  return (
    <g>
      <rect className="car-picture-panel" x={42} y={4} width={19} height={17} rx={2} />
      <rect className="car-picture-bar" x={44} y={7} width={14} height={3} />
      <rect className="car-picture-bar" x={44} y={12} width={8} height={3} opacity={0.6} />
      <rect className="car-picture-bar" x={44} y={17} width={4} height={2} opacity={0.4} />
    </g>
  );
}

const FRAME_XS = [10, 26, 42, 58, 74, 90, 106];
const FRAME_LINE_Y = 32;
const FRAME_BOX_SIZE = { width: 10, height: 9 };
const ESTIMATED_OPACITY = 0.35;

export function FrameTimeline({ isEstimated }: { readonly isEstimated: boolean }) {
  return (
    <Picture width={116}>
      <line className="car-picture-timeline" x1={4} y1={FRAME_LINE_Y} x2={112} y2={FRAME_LINE_Y} />
      {FRAME_XS.map((x) => (
        <line key={`tick-${x}`} className="car-picture-tick" x1={x} y1={FRAME_LINE_Y - 2.5} x2={x} y2={FRAME_LINE_Y + 2.5} />
      ))}
      {FRAME_XS.map((x, index) => {
        const isInferred = index % 2 === 0;
        if (!isInferred && !isEstimated) return null;
        return (
          <rect
            key={`box-${x}`}
            className="car-picture-frame-box"
            x={x - FRAME_BOX_SIZE.width / 2}
            y={17 - index * 1.5}
            {...FRAME_BOX_SIZE}
            opacity={isInferred ? 1 : ESTIMATED_OPACITY}
          />
        );
      })}
    </Picture>
  );
}

export function FrameKey({ isEstimated }: { readonly isEstimated: boolean }) {
  return (
    <Picture width={14} height={12} isBare>
      <rect className="car-picture-frame-box" x={1.5} y={1.5} width={11} height={9} opacity={isEstimated ? ESTIMATED_OPACITY : 1} />
    </Picture>
  );
}

export function ModelKey({ isCompared, isLine }: { readonly isCompared: boolean; readonly isLine: boolean }) {
  return (
    <Picture width={20} height={10} isBare>
      {isLine ? (
        <line className={`car-picture-key-line${isCompared ? " compared" : ""}`} x1={1} y1={5} x2={19} y2={5} />
      ) : (
        <rect className={`car-picture-tag${isCompared ? " compared" : ""}`} x={1} y={1} width={18} height={8} />
      )}
    </Picture>
  );
}
