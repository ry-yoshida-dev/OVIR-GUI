import { type KeyboardEvent, type ReactElement, useRef } from "react";
import { usePointerDrag } from "@/behaviors/usePointerDrag";
import "./Splitter.css";

interface SplitterProps {
  /** What the splitter resizes, read out by screen readers. */
  readonly label: string;
  readonly size: number;
  readonly minimum: number;
  readonly maximum: number;
  readonly onResize: (delta: number) => void;
  readonly isHorizontal?: boolean;
}

const KEY_STEP = 10;
const COARSE_KEY_STEP = 50;

/**
 * Divider between two panes, dragged or moved with the arrow keys, in larger steps with Shift.
 */
export function Splitter({ label, size, minimum, maximum, onResize, isHorizontal = false }: SplitterProps): ReactElement {
  const last = useRef(0);
  const drag = usePointerDrag<HTMLDivElement>({
    onDrag: (event) => {
      const position = isHorizontal ? event.clientY : event.clientX;
      if (event.type !== "pointerdown") onResize(position - last.current);
      last.current = position;
    },
  });
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const step = event.shiftKey ? COARSE_KEY_STEP : KEY_STEP;
    if (event.key === (isHorizontal ? "ArrowUp" : "ArrowLeft")) onResize(-step);
    else if (event.key === (isHorizontal ? "ArrowDown" : "ArrowRight")) onResize(step);
    else return;
    event.preventDefault();
  };
  return (
    <div
      className={`splitter${isHorizontal ? " horizontal" : ""}${drag.isDragging ? " active" : ""}`}
      role="separator"
      aria-label={label}
      aria-orientation={isHorizontal ? "horizontal" : "vertical"}
      aria-valuenow={Math.round(size)}
      aria-valuemin={minimum}
      aria-valuemax={maximum}
      tabIndex={0}
      onPointerDown={drag.onPointerDown}
      onPointerMove={drag.onPointerMove}
      onPointerUp={drag.onPointerUp}
      onPointerCancel={drag.onPointerCancel}
      onKeyDown={onKeyDown}
    />
  );
}
