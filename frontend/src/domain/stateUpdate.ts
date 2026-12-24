import type { StateUpdate } from "@/api/types";
import { isDeepEqual } from "./deepEquality";

/** The held value while the new one holds the same data, so that what is worked out from it is not worked out again. */
function heldIfEqual<Value>(held: Value, next: Value): Value {
  return isDeepEqual(held, next) ? held : next;
}

/**
 * State after an update from the server: the update itself when it has every open file, or the update with the
 * changed files put in place of their entries in the held media list. Entries, classes and review settings that
 * did not change keep their objects.
 *
 * Returns `null` when the update follows a media list other than the held one, which is then loaded whole.
 */
export function updatedState(held: StateUpdate | null, update: StateUpdate): StateUpdate | null {
  if (update.media_since === null) return update;
  if (held === null || update.media_since !== held.media_revision) return null;
  const updated: StateUpdate = {
    ...update,
    media_since: null,
    media: held.media,
    classes: heldIfEqual(held.classes, update.classes),
    thresholds: heldIfEqual(held.thresholds, update.thresholds),
    suppression: heldIfEqual(held.suppression, update.suppression),
  };
  if (update.media.length === 0) return updated;
  const changed = new Map(update.media.map((entry) => [entry.path, entry]));
  return { ...updated, media: held.media.map((entry) => changed.get(entry.path) ?? entry) };
}
