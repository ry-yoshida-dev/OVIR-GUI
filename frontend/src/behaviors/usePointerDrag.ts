import { type PointerEvent, useRef, useState } from "react";

interface PointerDragOptions<Target extends Element> {
  canStart?: (event: PointerEvent<Target>) => boolean;
  onDrag: (event: PointerEvent<Target>) => void;
  onDrop?: (event: PointerEvent<Target>) => void;
}

export interface PointerDrag<Target extends Element> {
  isDragging: boolean;
  onPointerDown: (event: PointerEvent<Target>) => void;
  onPointerMove: (event: PointerEvent<Target>) => void;
  onPointerUp: (event: PointerEvent<Target>) => void;
  onPointerCancel: (event: PointerEvent<Target>) => void;
}

/**
 * Tracks a drag that captures the pointer on a press of the main button, reporting the press and every move while
 * pressed to onDrag and the release to onDrop. A drag the browser cancels is dropped where the pointer last was.
 */
export function usePointerDrag<Target extends Element>({
  canStart,
  onDrag,
  onDrop,
}: PointerDragOptions<Target>): PointerDrag<Target> {
  const lastEvent = useRef<PointerEvent<Target> | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const isTracked = (event: PointerEvent<Target>) =>
    lastEvent.current !== null &&
    lastEvent.current.pointerId === event.pointerId;
  const stop = (event: PointerEvent<Target>, dropEvent: PointerEvent<Target>) => {
    lastEvent.current = null;
    setIsDragging(false);
    if (event.currentTarget.hasPointerCapture(event.pointerId))
      event.currentTarget.releasePointerCapture(event.pointerId);
    onDrop?.(dropEvent);
  };
  return {
    isDragging,
    onPointerDown: (event) => {
      if (lastEvent.current !== null || event.button !== 0) return;
      if (canStart !== undefined && !canStart(event)) return;
      lastEvent.current = event;
      setIsDragging(true);
      event.currentTarget.setPointerCapture(event.pointerId);
      onDrag(event);
    },
    onPointerMove: (event) => {
      if (!isTracked(event)) return;
      lastEvent.current = event;
      onDrag(event);
    },
    onPointerUp: (event) => {
      if (isTracked(event)) stop(event, event);
    },
    onPointerCancel: (event) => {
      if (isTracked(event) && lastEvent.current !== null)
        stop(event, lastEvent.current);
    },
  };
}
