import type { StateUpdate } from "@/api/types";

/**
 * State after an update from the server: the update itself when it has every open file, or the update with the
 * changed files put in place of their entries in the held media list. Entries that did not change keep their objects.
 *
 * Returns `null` when the update follows a media list other than the held one, which is then loaded whole.
 */
export function updatedState(held: StateUpdate | null, update: StateUpdate): StateUpdate | null {
  if (update.media_since === null) return update;
  if (held === null || update.media_since !== held.media_revision) return null;
  if (update.media.length === 0) return { ...update, media_since: null, media: held.media };
  const changed = new Map(update.media.map((entry) => [entry.path, entry]));
  const media = held.media.map((entry) => changed.get(entry.path) ?? entry);
  return { ...update, media_since: null, media };
}
