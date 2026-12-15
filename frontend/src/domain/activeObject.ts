import type { MarkEntry, PictureKey, PicturePrompt } from "@/api/types";

export type MarkContent = Omit<MarkEntry, "object_id">;

/**
 * Number of an object, empty until the server has given it one. Every edit of the object shares it, so an edit made
 * before the answer arrived still goes to the same object.
 */
export interface ObjectHandle {
  objectId: number | null;
}

/**
 * Object that the next click or drag changes.
 */
export interface ActiveObject {
  readonly handle: ObjectHandle;
  readonly objectId: number | null;
  // Picture the object is marked on; a number names another object on another picture.
  readonly picture: PictureKey;
  // Picture shown when the object was chosen on one that still has to open.
  readonly openedFrom: PictureKey | null;
  // Its mark with the edits that the state does not show yet.
  readonly draft: MarkContent | null;
  // Whether the state has listed the object; a new one is numbered before it is listed.
  readonly isListed: boolean;
}

export function isSamePicture(left: PictureKey, right: PictureKey): boolean {
  return left.path === right.path && left.frame === right.frame;
}

/**
 * Active object for an object that the state lists.
 */
export function listedObject(
  objectId: number,
  picture: PictureKey,
  openedFrom: PictureKey | null = null,
): ActiveObject {
  return { handle: { objectId }, objectId, picture, openedFrom, draft: null, isListed: true };
}

function isSameContent(left: MarkContent, right: MarkContent): boolean {
  const contentOf = (mark: MarkContent): string =>
    JSON.stringify([mark.class_name, mark.positive_points, mark.negative_points, mark.box]);
  return contentOf(left) === contentOf(right);
}

/**
 * Active object after the state changed: let go once it is gone or another picture is shown, and without its draft
 * once the state shows the edits. A tracked object stays active on every frame of its video. Returns the same object
 * when nothing changed.
 */
export function settledObject(
  active: ActiveObject,
  prompt: PicturePrompt,
  isSequential: boolean,
): ActiveObject | null {
  if (!isSamePicture(active.picture, prompt)) {
    if (active.openedFrom !== null && isSamePicture(active.openedFrom, prompt)) return active;
    if (!isSequential || active.picture.path !== prompt.path) return null;
    return {
      ...active,
      picture: { path: prompt.path, frame: prompt.frame },
      openedFrom: null,
      draft: null,
    };
  }
  if (active.openedFrom !== null) return { ...active, openedFrom: null };
  const mark = prompt.marks.find((entry) => entry.object_id === active.objectId);
  const isListed =
    mark !== undefined ||
    (isSequential && prompt.objects.some((entry) => entry.object_id === active.objectId));
  if (!isListed) return active.isListed ? null : active;
  const isDraftShown = active.draft !== null && mark !== undefined && isSameContent(active.draft, mark);
  if (active.isListed && !isDraftShown) return active;
  return { ...active, isListed: true, draft: isDraftShown ? null : active.draft };
}
