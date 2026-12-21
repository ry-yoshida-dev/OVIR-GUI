import { type ReactElement, useEffect, useLayoutEffect, useRef, useState } from "react";
import { placeAtAnchor, type ViewportPosition } from "@/domain/viewportPlacement";
import "./TooltipLayer.css";

const SHOW_DELAY_MS = 250;
const WARM_PERIOD_MS = 600;
const VIEWPORT_MARGIN = 6;
const STORED_TITLE_ATTRIBUTE = "data-tooltip-title";

interface ShownTooltip {
  text: string;
  anchor: DOMRect;
}

/** The element whose title is told and the one the tooltip is placed at; the same unless a group tells it. */
interface Hovered {
  readonly source: HTMLElement;
  readonly place: HTMLElement;
}

/**
 * What the pointer rests on: the nearest element with a title, or a control disabled while a job runs, which tells
 * the reason its group holds in place of its own title.
 */
function hoveredOf(target: EventTarget | null): Hovered | null {
  if (!(target instanceof Element)) return null;
  const disabled = target.closest(":disabled");
  const group = disabled?.closest(".waits-for-job");
  if (disabled instanceof HTMLElement && group instanceof HTMLElement) return { source: group, place: disabled };
  const anchor = target.closest(`[title], [${STORED_TITLE_ATTRIBUTE}]`);
  return anchor instanceof HTMLElement ? { source: anchor, place: anchor } : null;
}

function textOf(anchor: HTMLElement): string {
  const title = anchor.getAttribute("title");
  if (title !== null) {
    anchor.removeAttribute("title");
    anchor.setAttribute(STORED_TITLE_ATTRIBUTE, title);
    return title;
  }
  return anchor.getAttribute(STORED_TITLE_ATTRIBUTE) ?? "";
}

function restoreTitle(anchor: HTMLElement): void {
  const stored = anchor.getAttribute(STORED_TITLE_ATTRIBUTE);
  anchor.removeAttribute(STORED_TITLE_ATTRIBUTE);
  if (stored !== null && !anchor.hasAttribute("title")) anchor.setAttribute("title", stored);
}

/**
 * Replaces the native `title` tooltips of the whole page with one that appears quickly.
 *
 * While the pointer rests on an element with a `title`, the attribute is moved aside so the
 * browser's slow tooltip stays hidden, and it is put back when the pointer leaves. A control disabled inside a
 * `waits-for-job` group shows the title of the group beside itself, which says why it is disabled. A control
 * reached with the keyboard shows its tooltip too.
 */
export function TooltipLayer(): ReactElement | null {
  const [shown, setShown] = useState<ShownTooltip | null>(null);
  const [position, setPosition] = useState<ViewportPosition | null>(null);
  const bubble = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let current: Hovered | null = null;
    let showTimer: number | undefined;
    let lastHiddenAt = Number.NEGATIVE_INFINITY;
    let isVisible = false;

    const hide = (): void => {
      window.clearTimeout(showTimer);
      if (isVisible) lastHiddenAt = performance.now();
      isVisible = false;
      setShown(null);
    };

    // A title changed while the pointer rests, such as that of Undo once pressed, is told instead of the earlier one.
    const titleChanges = new MutationObserver(() => {
      if (current === null || !current.source.hasAttribute("title")) return;
      const text = textOf(current.source);
      if (!isVisible) return;
      if (text.trim() === "") hide();
      else setShown({ text, anchor: current.place.getBoundingClientRect() });
    });

    const follow = (hovered: Hovered): void => {
      current = hovered;
      titleChanges.observe(hovered.source, { attributes: true, attributeFilter: ["title"] });
    };

    const release = (): void => {
      titleChanges.disconnect();
      if (current !== null) restoreTitle(current.source);
      current = null;
      hide();
    };

    const show = (hovered: Hovered): void => {
      if (!hovered.place.isConnected) return;
      const text = textOf(hovered.source);
      if (text.trim() === "") return;
      isVisible = true;
      setShown({ text, anchor: hovered.place.getBoundingClientRect() });
    };

    const onPointerOver = (event: PointerEvent): void => {
      if (event.pointerType === "touch") return;
      const hovered = hoveredOf(event.target);
      if (hovered?.place === current?.place && hovered?.source === current?.source) {
        if (hovered !== null && hovered.source.hasAttribute("title")) textOf(hovered.source);
        return;
      }
      const wasVisible = isVisible;
      release();
      if (hovered === null) return;
      follow(hovered);
      if (textOf(hovered.source).trim() === "") return;
      const isWarm = wasVisible || performance.now() - lastHiddenAt < WARM_PERIOD_MS;
      if (isWarm) show(hovered);
      else showTimer = window.setTimeout(() => show(hovered), SHOW_DELAY_MS);
    };

    const onPointerOut = (event: PointerEvent): void => {
      if (event.relatedTarget === null) release();
    };

    // A control reached with the keyboard tells its title as if the pointer rested on it.
    let isKeyboardUsed = false;
    const onKeyDown = (): void => {
      isKeyboardUsed = true;
      hide();
    };
    const onPointerDown = (): void => {
      isKeyboardUsed = false;
      hide();
    };
    const onFocusIn = (event: FocusEvent): void => {
      if (!isKeyboardUsed) return;
      const hovered = hoveredOf(event.target);
      release();
      if (hovered === null) return;
      follow(hovered);
      showTimer = window.setTimeout(() => show(hovered), SHOW_DELAY_MS);
    };
    const onFocusOut = (): void => {
      if (isKeyboardUsed) release();
    };

    document.addEventListener("pointerover", onPointerOver);
    document.addEventListener("pointerout", onPointerOut);
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("keydown", onKeyDown, true);
    document.addEventListener("focusin", onFocusIn);
    document.addEventListener("focusout", onFocusOut);
    document.addEventListener("wheel", hide, { capture: true, passive: true });
    document.addEventListener("scroll", hide, true);
    window.addEventListener("blur", release);
    return () => {
      document.removeEventListener("pointerover", onPointerOver);
      document.removeEventListener("pointerout", onPointerOut);
      document.removeEventListener("pointerdown", onPointerDown, true);
      document.removeEventListener("keydown", onKeyDown, true);
      document.removeEventListener("focusin", onFocusIn);
      document.removeEventListener("focusout", onFocusOut);
      document.removeEventListener("wheel", hide, true);
      document.removeEventListener("scroll", hide, true);
      window.removeEventListener("blur", release);
      release();
    };
  }, []);

  useLayoutEffect(() => {
    if (shown === null || bubble.current === null) {
      setPosition(null);
      return;
    }
    setPosition(placeAtAnchor(shown.anchor, bubble.current.getBoundingClientRect(), VIEWPORT_MARGIN));
  }, [shown]);

  if (shown === null) return null;
  return (
    <div
      ref={bubble}
      className="tooltip"
      role="tooltip"
      style={position === null ? { visibility: "hidden" } : { left: position.left, top: position.top }}
    >
      {shown.text}
    </div>
  );
}
