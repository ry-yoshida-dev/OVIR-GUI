import { type KeyboardEvent, type RefObject, useLayoutEffect, useState } from "react";

const FOCUSABLE_SELECTOR = [
  "a[href]",
  "button:not(:disabled)",
  "input:not(:disabled)",
  "select:not(:disabled)",
  "textarea:not(:disabled)",
  "[tabindex]",
]
  .map((selector) => `${selector}:not([tabindex="-1"])`)
  .join(",");

/** Gives the focus back to the element that had it, unless it is gone. */
export function restoreFocus(previous: Element | null): void {
  if (previous instanceof HTMLElement && previous.isConnected) previous.focus();
}

/**
 * Keeps the keyboard focus inside a window over the page: the window takes the focus when it opens, unless one of its
 * fields took it already, Tab goes around within it, and closing it gives the focus back to where it was.
 */
export function useFocusScope(
  scope: RefObject<HTMLElement | null>,
): (event: KeyboardEvent<HTMLElement>) => void {
  // Read while rendering, since a field with autoFocus takes the focus before any effect runs.
  const [previous] = useState(() => document.activeElement);

  useLayoutEffect(() => {
    const element = scope.current;
    if (element !== null && !element.contains(document.activeElement)) element.focus();
    return () => restoreFocus(previous);
  }, [scope, previous]);

  return (event) => {
    const element = scope.current;
    if (event.key !== "Tab" || event.defaultPrevented || element === null) return;
    const focusable = [...element.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)].filter(
      (candidate) => candidate.getClientRects().length > 0,
    );
    const first = focusable[0];
    const last = focusable.at(-1);
    if (first === undefined || last === undefined) {
      event.preventDefault();
      return;
    }
    const active = document.activeElement;
    if (event.shiftKey && (active === first || active === element)) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    }
  };
}
