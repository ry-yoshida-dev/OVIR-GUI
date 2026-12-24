import { useEffect, useEffectEvent } from "react";
import { isConvertingText } from "@/behaviors/textConversion";

interface EscapeLayer {
  readonly onEscape: (event: KeyboardEvent) => void;
}

const layers: EscapeLayer[] = [];

function handleKeyDown(event: KeyboardEvent): void {
  const top = layers.at(-1);
  if (event.key !== "Escape" || top === undefined || event.defaultPrevented || isConvertingText(event)) return;
  // Marked as handled, so window listeners for Escape outside every layer, such as the drawing tools, leave it.
  event.preventDefault();
  top.onEscape(event);
}

/**
 * Lets Escape close a popup, panel or dialog: only the one opened last of those open handles it, so Escape in a menu
 * closes the menu and leaves the panel or dialog it opened from. The key event is marked with preventDefault.
 *
 * An Escape undoing the conversion of typed text, e.g. into Japanese, is left to the input method.
 *
 * Escape is taken as it bubbles up to the document, so a field inside that handles it first, such as one cancelling an
 * edit, keeps it by stopping it or marking it handled.
 */
export function useEscapeLayer(onEscape: (event: KeyboardEvent) => void, isActive = true): void {
  const escape = useEffectEvent((event: KeyboardEvent) => onEscape(event));

  useEffect(() => {
    if (!isActive) return;
    const layer: EscapeLayer = { onEscape: (event) => escape(event) };
    if (layers.length === 0) document.addEventListener("keydown", handleKeyDown);
    layers.push(layer);
    return () => {
      layers.splice(layers.indexOf(layer), 1);
      if (layers.length === 0) document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isActive]);
}
