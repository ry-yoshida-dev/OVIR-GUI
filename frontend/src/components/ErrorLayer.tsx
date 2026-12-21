import { type ReactElement, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  dismissError,
  isModifierKey,
  isOnScreen,
  type ShownError,
  shownError,
  subscribeToErrors,
  trackActionOrigins,
  unplaceError,
} from "@/behaviors/errorReports";
import { type BubblePlacement, placeBubble } from "@/domain/viewportPlacement";
import "./ErrorLayer.css";

const VIEWPORT_MARGIN = 8;
const MAXIMUM_BUBBLE_WIDTH = 360;
const MINIMUM_BUBBLE_WIDTH = 240;
/** How far a bubble may reach past the right edge of its control, e.g. over a settings button beside it. */
const BUBBLE_OVERHANG = 48;
const FIELD_GAP = 3;
/** Set on a field that shows its own error in place, such as a row of the class tree. */
export const INLINE_ERROR_ATTRIBUTE = "data-inline-error";

function isField(element: HTMLElement): element is HTMLInputElement | HTMLTextAreaElement {
  return (
    element instanceof HTMLTextAreaElement ||
    (element instanceof HTMLInputElement && !["button", "checkbox", "radio", "submit", "range"].includes(element.type))
  );
}

/** Where an error points: the box of its control, or the point clicked. */
function anchorBoxOf(error: ShownError): { left: number; top: number; bottom: number; width: number } {
  if (error.origin.kind === "point") {
    const { x, y } = error.origin;
    return { left: x - 20, top: y, bottom: y, width: 40 };
  }
  return error.origin.element.getBoundingClientRect();
}

/**
 * Shows the error of what the user did beside the control they did it with: under a field being typed in, which turns
 * red until it is changed, or in a speech bubble pointing at a button or the point clicked until the next action.
 */
export function ErrorLayer(): ReactElement | null {
  const error = useSyncExternalStore(subscribeToErrors, shownError);
  useEffect(() => trackActionOrigins(), []);
  if (error === null) return null;
  const { origin } = error;
  if (origin.kind === "control" && isField(origin.element))
    return <FieldError key={error.id} error={error} field={origin.element} />;
  return <ErrorBubble key={error.id} error={error} />;
}

interface FieldErrorProps {
  readonly error: ShownError;
  readonly field: HTMLInputElement | HTMLTextAreaElement;
}

function FieldError({ error, field }: FieldErrorProps): ReactElement | null {
  const [box, setBox] = useState<DOMRect>(() => field.getBoundingClientRect());
  const isInline = field.hasAttribute(INLINE_ERROR_ATTRIBUTE);

  useEffect(() => {
    field.setAttribute("aria-invalid", "true");
    const clear = () => dismissError(error.id);
    field.addEventListener("input", clear);
    let frame = 0;
    const follow = () => {
      if (!field.isConnected) {
        clear();
        return;
      }
      const next = field.getBoundingClientRect();
      setBox((current) => (current.left === next.left && current.bottom === next.bottom ? current : next));
      frame = requestAnimationFrame(follow);
    };
    frame = requestAnimationFrame(follow);
    return () => {
      cancelAnimationFrame(frame);
      field.removeEventListener("input", clear);
      field.removeAttribute("aria-invalid");
    };
  }, [error.id, field]);

  if (isInline) return null;
  return (
    <div className="field-error floating" role="alert" style={{ left: box.left, top: box.bottom + FIELD_GAP }}>
      {error.message}
    </div>
  );
}

interface ErrorBubbleProps {
  readonly error: ShownError;
}

function ErrorBubble({ error }: ErrorBubbleProps): ReactElement {
  const bubble = useRef<HTMLDivElement>(null);
  const [placement, setPlacement] = useState<BubblePlacement | null>(null);
  const [widths, setWidths] = useState({ minimum: 0, maximum: MAXIMUM_BUBBLE_WIDTH });

  useLayoutEffect(() => {
    let frame = 0;
    const follow = () => {
      const { origin } = error;
      if (origin.kind === "control" && !isOnScreen(origin.element)) {
        unplaceError(error.id);
        return;
      }
      const anchor = anchorBoxOf(error);
      // About as wide as its control, so it reads as belonging to it.
      const minimum = origin.kind === "control" ? Math.min(anchor.width, MAXIMUM_BUBBLE_WIDTH) : 0;
      const maximum =
        origin.kind === "control"
          ? Math.min(MAXIMUM_BUBBLE_WIDTH, Math.max(MINIMUM_BUBBLE_WIDTH, anchor.width + BUBBLE_OVERHANG))
          : MAXIMUM_BUBBLE_WIDTH;
      setWidths((current) =>
        current.minimum === minimum && current.maximum === maximum ? current : { minimum, maximum },
      );
      if (bubble.current !== null) {
        const next = placeBubble(
          anchor,
          bubble.current.getBoundingClientRect(),
          { width: window.innerWidth, height: window.innerHeight },
          VIEWPORT_MARGIN,
        );
        setPlacement((current) =>
          current !== null &&
          current.left === next.left &&
          current.top === next.top &&
          current.arrowLeft === next.arrowLeft &&
          current.isAbove === next.isAbove
            ? current
            : next,
        );
      }
      frame = requestAnimationFrame(follow);
    };
    follow();
    return () => cancelAnimationFrame(frame);
  }, [error]);

  useEffect(() => {
    const clear = () => dismissError(error.id);
    const onPointerDown = (event: PointerEvent) => {
      if (!(event.target instanceof Node && bubble.current?.contains(event.target))) clear();
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (!isModifierKey(event.key)) clear();
    };
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("keydown", onKeyDown, true);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown, true);
      document.removeEventListener("keydown", onKeyDown, true);
    };
  }, [error.id]);

  return (
    <div
      ref={bubble}
      className={`error-bubble${placement?.isAbove === false ? " below" : ""}`}
      role="alert"
      style={
        placement === null
          ? { visibility: "hidden", minWidth: widths.minimum, maxWidth: widths.maximum }
          : { left: placement.left, top: placement.top, minWidth: widths.minimum, maxWidth: widths.maximum }
      }
    >
      <div className="body">{error.message}</div>
      <button
        className="ghost icon"
        title="Dismiss"
        aria-label="Dismiss the error"
        onClick={() => dismissError(error.id)}
      >
        ✕
      </button>
      <span className="error-bubble-arrow" style={{ left: placement?.arrowLeft ?? 0 }} />
    </div>
  );
}
