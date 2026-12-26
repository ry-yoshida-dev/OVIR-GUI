import type { HTMLAttributes } from "react";
import type { ClassDrawing, ClassEntry } from "@/api/types";
import { type Guard, isNumber, isString, objectOf, oneOf, variantOf } from "@/domain/guards";
import { clamp } from "@/domain/numbers";
import { countedNoun } from "@/domain/statisticsFormat";

export type TreeRow =
  | { readonly kind: "class"; readonly classIndex: number }
  | { readonly kind: "phrase"; readonly classIndex: number; readonly phraseIndex: number }
  | { readonly kind: "reference"; readonly classIndex: number; readonly name: string; readonly digest: string }
  | { readonly kind: "drawing"; readonly classIndex: number; readonly drawingKey: string };

/** Id of the selected row's element, by which the tree tells assistive technology the row it is on. */
export const SELECTED_ROW_ID = "class-tree-selected-row";

/** Place of a row among those of its level, told to assistive technology since rows out of view are not drawn. */
export interface TreePlace {
  readonly index: number;
  readonly count: number;
}

/**
 * Attributes of the element of a row, making it an item of the tree.
 */
export function treeItemAttributes(level: 1 | 2, isSelected: boolean, place: TreePlace): HTMLAttributes<HTMLElement> {
  return {
    id: isSelected ? SELECTED_ROW_ID : undefined,
    role: "treeitem",
    "aria-level": level,
    "aria-selected": isSelected,
    "aria-posinset": place.index + 1,
    "aria-setsize": place.count,
  };
}

/**
 * Identity of a drawing row: its kind, picture and, for a mark, its object.
 */
export function drawingKeyOf(drawing: ClassDrawing): string {
  const object = drawing.kind === "mark" ? drawing.object_id : "";
  return `${drawing.kind}:${drawing.path}:${drawing.frame ?? ""}:${object}`;
}

/** Classes following each other in the tree: one drawn whole, or several that are one row each. */
export interface ClassRun {
  readonly first: number;
  readonly count: number;
  readonly isWhole: boolean;
}

/** Splits the classes into those drawn whole, such as expanded ones, and the runs of single rows between them. */
export function classRunsOf(classCount: number, isWhole: (classIndex: number) => boolean): ClassRun[] {
  const runs: ClassRun[] = [];
  for (let classIndex = 0; classIndex < classCount; classIndex += 1) {
    const last = runs.at(-1);
    if (isWhole(classIndex)) runs.push({ first: classIndex, count: 1, isWhole: true });
    else if (last === undefined || last.isWhole) runs.push({ first: classIndex, count: 1, isWhole: false });
    else runs[runs.length - 1] = { ...last, count: last.count + 1 };
  }
  return runs;
}

export type Editing =
  | { readonly kind: "rename-class"; readonly classIndex: number }
  | { readonly kind: "rename-phrase"; readonly classIndex: number; readonly phraseIndex: number }
  | { readonly kind: "new-class"; readonly position: number }
  | { readonly kind: "new-phrase"; readonly classIndex: number; readonly position: number };

export type DragPayload =
  | { readonly kind: "phrase"; readonly classIndex: number; readonly phraseIndex: number }
  | { readonly kind: "reference"; readonly classIndex: number; readonly name: string; readonly digest: string };

type PhraseDrag = Extract<DragPayload, { kind: "phrase" }>;
type ReferenceDrag = Extract<DragPayload, { kind: "reference" }>;

export const isDragPayload: Guard<DragPayload> = variantOf<DragPayload>("kind", {
  phrase: objectOf<PhraseDrag>({ kind: oneOf("phrase"), classIndex: isNumber, phraseIndex: isNumber }),
  reference: objectOf<ReferenceDrag>({
    kind: oneOf("reference"),
    classIndex: isNumber,
    name: isString,
    digest: isString,
  }),
});

export type DropTarget =
  | { readonly kind: "into-class"; readonly classIndex: number }
  | { readonly kind: "before-class"; readonly classIndex: number }
  | { readonly kind: "before-phrase"; readonly classIndex: number; readonly phraseIndex: number }
  | { readonly kind: "end" };

export interface RemovalBody {
  readonly class_names: readonly string[];
  readonly phrases: readonly { class_name: string; phrase: string }[];
  readonly references: readonly { class_name: string; name: string; digest: string }[];
}

export function isSameRow(left: TreeRow | null, right: TreeRow): boolean {
  if (left === null || left.kind !== right.kind) return false;
  if (left.classIndex !== right.classIndex) return false;
  switch (left.kind) {
    case "class":
      return true;
    case "phrase":
      return right.kind === "phrase" && left.phraseIndex === right.phraseIndex;
    case "reference":
      return (
        right.kind === "reference" &&
        left.digest === right.digest &&
        left.name === right.name
      );
    case "drawing":
      return right.kind === "drawing" && left.drawingKey === right.drawingKey;
    default: {
      const unknown: never = left;
      throw new TypeError(`Unknown row: ${JSON.stringify(unknown)}`);
    }
  }
}

/** A row the server was asked to add, known by what was typed until the classes show it. */
export type AddedRow =
  | { readonly kind: "class"; readonly classIndex: number; readonly name: string }
  | {
      readonly kind: "phrase";
      readonly classIndex: number;
      readonly phraseIndex: number;
      readonly className: string;
      readonly phrase: string;
    };

/** Collapses the spaces of a name or prompt as the server does. */
function normalized(text: string): string {
  return text.trim().replace(/\s+/g, " ");
}

/** Name of a class typed as "class" or "class: prompt, prompt". */
export function typedClassNameOf(text: string): string {
  return normalized(text.split(":")[0] ?? "");
}

/** The first of the prompts typed as "prompt, prompt". */
export function typedPhraseOf(text: string): string {
  return text.split(",").map(normalized).find((phrase) => phrase !== "") ?? "";
}

/** Where an added row is among the classes; null while they do not show it yet. */
export function shownAddedRow(added: AddedRow, classes: readonly ClassEntry[]): TreeRow | null {
  switch (added.kind) {
    case "class": {
      const classIndex = classes.findIndex((entry) => entry.name === added.name);
      return classIndex < 0 ? null : { kind: "class", classIndex };
    }
    case "phrase": {
      const classIndex = classes.findIndex((entry) => entry.name === added.className);
      const phraseIndex = classes[classIndex]?.phrases.indexOf(added.phrase) ?? -1;
      return phraseIndex < 0 ? null : { kind: "phrase", classIndex, phraseIndex };
    }
    default: {
      const unknown: never = added;
      throw new TypeError(`Unknown row: ${JSON.stringify(unknown)}`);
    }
  }
}

export function isRowPresent(row: TreeRow, classes: readonly ClassEntry[]): boolean {
  const entry = classes[row.classIndex];
  if (entry === undefined) return false;
  switch (row.kind) {
    case "class":
      return true;
    case "phrase":
      return row.phraseIndex < entry.phrases.length;
    case "reference":
      return entry.references.some(
        (reference) => reference.digest === row.digest,
      );
    case "drawing":
      return entry.drawings.some((drawing) => drawingKeyOf(drawing) === row.drawingKey);
    default: {
      const unknown: never = row;
      throw new TypeError(`Unknown row: ${JSON.stringify(unknown)}`);
    }
  }
}

/**
 * Where a row is once the classes changed, so that a row given by position stays on the same class and prompt when
 * others come or go before it, such as by an undo. A renamed one keeps its position; null when the row is gone.
 */
export function followedRow(
  row: TreeRow,
  previous: readonly ClassEntry[],
  classes: readonly ClassEntry[],
): TreeRow | null {
  const entry = previous[row.classIndex];
  if (entry === undefined) return isRowPresent(row, classes) ? row : null;
  const found = classes.findIndex((candidate) => candidate.name === entry.name);
  if (found < 0 && classes.length !== previous.length) return null;
  const classIndex = found < 0 ? row.classIndex : found;
  const followed: TreeRow = { ...row, classIndex };
  if (followed.kind !== "phrase") return isRowPresent(followed, classes) ? followed : null;
  const phrase = entry.phrases[followed.phraseIndex];
  const phrases = classes[classIndex]?.phrases ?? [];
  const phraseIndex = phrase === undefined ? -1 : phrases.indexOf(phrase);
  if (phraseIndex >= 0) return { ...followed, phraseIndex };
  return phrases.length === entry.phrases.length ? followed : null;
}

/** The rows in the order they are drawn, with those inside the collapsed classes left out. */
export function shownRowsOf(classes: readonly ClassEntry[], expanded: ReadonlySet<string>): TreeRow[] {
  return classes.flatMap((entry, classIndex): TreeRow[] => [
    { kind: "class", classIndex },
    ...(expanded.has(entry.name)
      ? [
          ...entry.phrases.map((_, phraseIndex): TreeRow => ({ kind: "phrase", classIndex, phraseIndex })),
          ...entry.references.map(
            ({ name, digest }): TreeRow => ({ kind: "reference", classIndex, name, digest }),
          ),
          ...entry.drawings.map(
            (drawing): TreeRow => ({ kind: "drawing", classIndex, drawingKey: drawingKeyOf(drawing) }),
          ),
        ]
      : []),
  ]);
}

/** The row the given number of rows after the selected one, or the nearest end; from none, the first or the last. */
export function rowStepsAway(rows: readonly TreeRow[], selected: TreeRow | null, steps: number): TreeRow | null {
  const index = rows.findIndex((row) => isSameRow(selected, row));
  if (index < 0) return (steps > 0 ? rows[0] : rows.at(-1)) ?? null;
  return rows[clamp(index + steps, 0, rows.length - 1)] ?? null;
}

/**
 * Says what a class holds, such as "3 prompts, 1 reference image and 2 drawings", or null when it holds nothing.
 */
export function contentsTextOf(entry: ClassEntry): string | null {
  const parts = [
    entry.phrases.length > 0 ? countedNoun(entry.phrases.length, "prompt") : null,
    entry.references.length > 0 ? countedNoun(entry.references.length, "reference image") : null,
    entry.drawings.length > 0 ? countedNoun(entry.drawings.length, "drawing") : null,
  ].filter((part) => part !== null);
  const last = parts.pop();
  if (last === undefined) return null;
  return parts.length === 0 ? last : `${parts.join(", ")} and ${last}`;
}

/** What removes a row, told by name so that it stays right when another removal moves the rows; null when it is gone. */
export function removalOf(row: Exclude<TreeRow, { kind: "drawing" }>, classes: readonly ClassEntry[]): RemovalBody | null {
  const entry = classes[row.classIndex];
  if (entry === undefined) return null;
  const { name: class_name } = entry;
  const nothing: RemovalBody = { class_names: [], phrases: [], references: [] };
  switch (row.kind) {
    case "class":
      return { ...nothing, class_names: [class_name] };
    case "phrase": {
      const phrase = entry.phrases[row.phraseIndex];
      return phrase === undefined ? null : { ...nothing, phrases: [{ class_name, phrase }] };
    }
    case "reference":
      return { ...nothing, references: [{ class_name, name: row.name, digest: row.digest }] };
  }
}
