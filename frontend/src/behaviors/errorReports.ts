/**
 * Errors of what the user did, shown beside the control they did it with.
 *
 * Every press, click and key is recorded as the origin of the action it starts: the control under it, or the point
 * clicked when no control is there, such as a spot on the picture. An action takes the origin when it starts, so an
 * error arriving later still points at what started it. An error with no origin on screen, such as a failed load
 * nobody asked for, goes to the handlers registered with `onUnplacedError` instead.
 */

export type ErrorOrigin =
  | { readonly kind: "control"; readonly element: HTMLElement }
  | { readonly kind: "point"; readonly x: number; readonly y: number };

export interface ShownError {
  readonly id: number;
  readonly message: string;
  readonly origin: ErrorOrigin;
}

const CONTROL_SELECTOR =
  'button, input, textarea, select, a[href], [role="button"], [role="menuitem"], [role="option"], [role="tab"], [tabindex]:not([tabindex="-1"])';

const MODIFIER_KEYS: ReadonlySet<string> = new Set(["Shift", "Control", "Alt", "Meta"]);

let lastOrigin: ErrorOrigin | null = null;
let shown: ShownError | null = null;
let errorCounter = 0;
const listeners = new Set<() => void>();
const unplacedHandlers = new Set<(message: string) => void>();

/** Whether a key only modifies others, so pressing it starts no action and leaves a shown error in place. */
export function isModifierKey(key: string): boolean {
  return MODIFIER_KEYS.has(key);
}

function controlOf(target: EventTarget | null): HTMLElement | null {
  if (!(target instanceof Element)) return null;
  const control = target.closest(CONTROL_SELECTOR);
  return control instanceof HTMLElement ? control : null;
}

/** Whether an element can be pointed at: still on the page and taking up room. */
export function isOnScreen(element: HTMLElement): boolean {
  if (!element.isConnected) return false;
  const box = element.getBoundingClientRect();
  return box.width > 0 && box.height > 0;
}

function placed(origin: ErrorOrigin | null): ErrorOrigin | null {
  if (origin === null || origin.kind === "point") return origin;
  if (isOnScreen(origin.element)) return origin;
  // A menu or popover closed by the choice gives the focus back to the control that opened it.
  const focused = controlOf(document.activeElement);
  return focused !== null && focused !== document.body && isOnScreen(focused)
    ? { kind: "control", element: focused }
    : null;
}

function emit(): void {
  for (const listener of listeners) listener();
}

/**
 * Records the origin of every action until the returned function is called; call once for the page.
 */
export function trackActionOrigins(): () => void {
  const onPointerDown = (event: PointerEvent) => {
    const control = controlOf(event.target);
    lastOrigin =
      control !== null ? { kind: "control", element: control } : { kind: "point", x: event.clientX, y: event.clientY };
  };
  const onKeyDown = (event: KeyboardEvent) => {
    if (isModifierKey(event.key)) return;
    const control = controlOf(event.target);
    lastOrigin = control === null ? null : { kind: "control", element: control };
  };
  const onDrop = (event: DragEvent) => {
    lastOrigin = { kind: "point", x: event.clientX, y: event.clientY };
  };
  document.addEventListener("pointerdown", onPointerDown, true);
  document.addEventListener("keydown", onKeyDown, true);
  document.addEventListener("drop", onDrop, true);
  return () => {
    document.removeEventListener("pointerdown", onPointerDown, true);
    document.removeEventListener("keydown", onKeyDown, true);
    document.removeEventListener("drop", onDrop, true);
  };
}

/** Where the action starting now was started from; take it before awaiting anything. */
export function takeOrigin(): ErrorOrigin | null {
  return lastOrigin;
}

/** Makes a control the origin of the action starting now, e.g. the button of a keyboard shortcut. */
export function startFrom(element: Element | null): void {
  lastOrigin = element instanceof HTMLElement ? { kind: "control", element } : null;
}

/**
 * Shows an error beside where its action started, replacing the one shown; with no such place on screen it goes to
 * the handlers of `onUnplacedError`.
 */
export function reportError(message: string, origin: ErrorOrigin | null = takeOrigin()): void {
  const where = placed(origin);
  if (where === null) {
    for (const handler of unplacedHandlers) handler(message);
    return;
  }
  errorCounter += 1;
  shown = { id: errorCounter, message, origin: where };
  emit();
}

/** Hides the error shown; with an id, only if it is still that error. */
export function dismissError(id?: number): void {
  if (shown === null || (id !== undefined && shown.id !== id)) return;
  shown = null;
  emit();
}

/** Moves the error shown to the handlers of `onUnplacedError`, e.g. when what it pointed at went away. */
export function unplaceError(id: number): void {
  if (shown === null || shown.id !== id) return;
  const { message } = shown;
  dismissError(id);
  for (const handler of unplacedHandlers) handler(message);
}

export function shownError(): ShownError | null {
  return shown;
}

export function subscribeToErrors(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Calls the handler with every error that has no place on screen, returning what stops it. */
export function onUnplacedError(handler: (message: string) => void): () => void {
  unplacedHandlers.add(handler);
  return () => {
    unplacedHandlers.delete(handler);
  };
}
