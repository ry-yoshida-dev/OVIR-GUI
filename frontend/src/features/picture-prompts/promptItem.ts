/**
 * One drawing on the shown picture: an object marked there, or an exemplar box.
 */
export type PromptItem =
  | { readonly kind: "object"; readonly objectId: number }
  | { readonly kind: "exemplar"; readonly exemplarId: number };

export function isSameItem(left: PromptItem | null, right: PromptItem | null): boolean {
  if (left === null || right === null) return left === right;
  if (left.kind === "object") return right.kind === "object" && left.objectId === right.objectId;
  return right.kind === "exemplar" && left.exemplarId === right.exemplarId;
}
