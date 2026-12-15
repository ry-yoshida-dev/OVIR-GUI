import type { KeyboardEvent } from "react";

/**
 * Key handler that lets Enter or Space press a focusable element which is not a button; keys pressed on a control
 * inside the element are left to that control.
 */
export function onPressKeys(onPress: () => void): (event: KeyboardEvent<Element>) => void {
  return (event) => {
    if (event.target !== event.currentTarget || (event.key !== "Enter" && event.key !== " ")) return;
    event.preventDefault();
    onPress();
  };
}
