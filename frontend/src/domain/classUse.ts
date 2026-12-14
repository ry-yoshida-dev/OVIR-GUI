import type { PromptModeValue } from "@/api/types";

/**
 * What to say beside the classes when the chosen model leaves out some or all of their prompts.
 */
export function classUseNoteOf(mode: PromptModeValue): string | undefined {
  switch (mode) {
    case "classes":
      return undefined;
    case "marks":
      return "only clicks and boxes";
    case "automatic":
      return "not used";
    default: {
      const unhandled: never = mode;
      throw new RangeError(`Unknown prompt mode: ${String(unhandled)}`);
    }
  }
}
