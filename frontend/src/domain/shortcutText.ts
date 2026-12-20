/** Whether the browser runs on a Mac, iPhone or iPad, whose shortcuts are written with the Command sign. */
const IS_APPLE = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

/**
 * The key held for shortcuts as the platform names it: ⌘ on Apple machines, Ctrl elsewhere.
 * The app takes Ctrl on Apple machines as well; only the text follows the platform.
 */
export function commandKeyText(isApple: boolean = IS_APPLE): string {
  return isApple ? "⌘" : "Ctrl";
}

/** A Command or Ctrl shortcut written the way the platform writes it, such as ⇧⌘Z on a Mac and Ctrl+Shift+Z elsewhere. */
export function shortcutText(key: string, isShifted = false, isApple: boolean = IS_APPLE): string {
  if (isApple) return `${isShifted ? "⇧" : ""}⌘${key}`;
  return `Ctrl+${isShifted ? "Shift+" : ""}${key}`;
}
