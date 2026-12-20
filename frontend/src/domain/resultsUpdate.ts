import type { ResultPicture, ResultsUpdate } from "@/api/types";

function pictureKey(picture: ResultPicture): string {
  return `${picture.frame ?? ""}:${picture.path}`;
}

/**
 * Result table after an update from the server: the update itself when it is the whole table, or the held table with
 * the changed pictures put in their place. Pictures that did not change keep their objects.
 *
 * Returns `null` when the update follows a table other than the held one, which is then loaded whole.
 */
export function updatedResults(held: ResultsUpdate | null, update: ResultsUpdate): ResultsUpdate | null {
  if (update.since === null) return update;
  if (held === null || held.paths === null || update.since !== held.revision) return null;
  if (update.revision === held.revision) return held;
  const changed = new Map(update.pictures.map((picture) => [pictureKey(picture), picture]));
  const pictures = held.pictures.map((picture) => {
    const key = pictureKey(picture);
    const replacement = changed.get(key);
    if (replacement === undefined) return picture;
    changed.delete(key);
    return replacement;
  });
  if (changed.size > 0) {
    const positions = new Map(held.paths.map((path, position) => [path, position]));
    const positionOf = (picture: ResultPicture) => positions.get(picture.path) ?? positions.size;
    pictures.push(...changed.values());
    pictures.sort((a, b) => positionOf(a) - positionOf(b) || (a.frame ?? 0) - (b.frame ?? 0));
  }
  return { ...update, since: null, paths: held.paths, pictures };
}
