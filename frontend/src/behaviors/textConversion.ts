import type { KeyboardEvent as ReactKeyboardEvent } from "react";

/** Key code browsers give to the keys an input method takes. */
const INPUT_METHOD_KEY_CODE = 229;

/**
 * Whether an input method takes the key, e.g. Enter confirming a Japanese conversion or Escape undoing it, so that the
 * page must leave it alone. Safari ends the conversion before it reports the confirming Enter, which only the key code
 * still tells.
 */
export function isConvertingText(event: KeyboardEvent | ReactKeyboardEvent): boolean {
  const key = "nativeEvent" in event ? event.nativeEvent : event;
  return key.isComposing || key.keyCode === INPUT_METHOD_KEY_CODE;
}
