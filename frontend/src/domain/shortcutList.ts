import { shortcutText } from "./shortcutText";

/** Keys pressed for one shortcut: each entry is one way, e.g. [["←", "→"], ["PgUp", "PgDn"]] for "← → or PgUp PgDn". */
export type ShortcutKeys = readonly (readonly string[])[];

export interface ShortcutEntry {
  readonly keys: ShortcutKeys;
  readonly action: string;
}

export interface ShortcutGroup {
  /** Where the keys act. */
  readonly title: string;
  readonly entries: readonly ShortcutEntry[];
}

export interface ShortcutColumns {
  readonly left: readonly ShortcutGroup[];
  readonly right: readonly ShortcutGroup[];
}

/**
 * Every key the app answers, grouped by where it acts, in two columns for the shortcut list; Command shortcuts are
 * written the way the platform writes them. Kept beside the handlers it describes: change both together.
 */
export function shortcutColumns(isApple?: boolean): ShortcutColumns {
  const command = (key: string, isShifted = false) => shortcutText(key, isShifted, isApple);
  return {
    left: [
      {
        title: "Anywhere",
        entries: [
          { keys: [[command("1"), command("2"), command("3")]], action: "Switch the task tab" },
          { keys: [[command("O")]], action: "Open files from the server" },
          { keys: [[command("E")]], action: "Export" },
          { keys: [[command("I")]], action: "Statistics" },
          { keys: [["?"]], action: "This list" },
        ],
      },
      {
        title: "Picture and video frames",
        entries: [
          { keys: [["←", "→"], ["PgUp", "PgDn"]], action: "Previous or next picture" },
          { keys: [["←", "→"]], action: "Previous or next frame of a video" },
          { keys: [["⇧←", "⇧→"]], action: "10 frames back or forward" },
          { keys: [["Home", "End"]], action: "First or last frame" },
        ],
      },
      {
        title: "Video player",
        entries: [
          { keys: [["Space"], ["K"]], action: "Play or pause" },
          { keys: [["←", "→"], ["J", "L"]], action: "10 s back or forward" },
          { keys: [[",", "."]], action: "Previous or next frame" },
          { keys: [["PgUp", "PgDn"]], action: "Previous or next video" },
        ],
      },
      {
        title: "Gallery",
        entries: [
          { keys: [["←", "→", "↑", "↓"]], action: "Choose a tile" },
          { keys: [["↵"]], action: "Open it" },
          { keys: [["Space"]], action: "Keep or reject" },
        ],
      },
    ],
    right: [
      {
        title: "Findings table",
        entries: [
          { keys: [["↑", "↓"]], action: "Choose a row" },
          { keys: [["Space"]], action: "Keep or reject the finding" },
        ],
      },
      {
        title: "Media list",
        entries: [
          { keys: [["↑", "↓"]], action: "Choose a file" },
          { keys: [["Delete"]], action: "Close the checked files" },
        ],
      },
      {
        title: "Models table",
        entries: [{ keys: [["Delete"]], action: "Remove the checked models" }],
      },
      {
        title: "Classes",
        entries: [
          { keys: [["↑", "↓", "←", "→"]], action: "Choose, fold or unfold" },
          { keys: [["↵"]], action: "Add a class or prompt" },
          { keys: [["F2"]], action: "Rename" },
          { keys: [["Delete"]], action: "Remove" },
        ],
      },
      {
        title: "Review chart",
        entries: [
          { keys: [["←", "→"], ["⇧←", "⇧→"]], action: "Lower or raise the minimum" },
          { keys: [["↵"]], action: "Type the minimum" },
          { keys: [["Delete"]], action: "Back to the standard minimum" },
        ],
      },
      {
        title: "Picture prompts",
        entries: [
          { keys: [["P"], ["E"]], action: "Mark or exemplar tool" },
          { keys: [["N"]], action: "Finish the object" },
          { keys: [["Delete"]], action: "Remove the chosen mark" },
          { keys: [[command("Z"), command("Z", true)]], action: "Undo or redo" },
          { keys: [["Esc"]], action: "Stop drawing" },
        ],
      },
    ],
  };
}
