import { type DragEvent, useState } from "react";
import { api } from "@/api/client";
import type { ClassEntry } from "@/api/types";
import { parsedOrNull } from "@/domain/guards";
import { type DragPayload, type DropTarget, isDragPayload } from "./class-tree/classTreeModel";

const DRAG_TYPE = "application/x-ovir-query";

export interface ClassTreeDrag {
  /** Where the dragged row would be put. */
  readonly dropTarget: DropTarget | null;
  readonly clearDropTarget: () => void;
  readonly onDragStart: (event: DragEvent, payload: DragPayload) => void;
  readonly onDragOver: (event: DragEvent, target: DropTarget) => void;
  readonly onDrop: (event: DragEvent) => Promise<void>;
}

/**
 * Moves prompts and reference images between the classes by dragging their rows.
 *
 * @param run Sends an edit to the server, telling whether it was done.
 * @param expand Unfolds the class a prompt was dropped on.
 */
export function useClassTreeDrag(
  classes: readonly ClassEntry[],
  run: (action: () => Promise<unknown>) => Promise<boolean>,
  expand: (name: string) => void,
): ClassTreeDrag {
  const [dropTarget, setDropTarget] = useState<DropTarget | null>(null);

  const onDragStart = (event: DragEvent, payload: DragPayload) => {
    event.dataTransfer.setData(DRAG_TYPE, JSON.stringify(payload));
    event.dataTransfer.effectAllowed = "move";
  };

  const acceptsDrag = (event: DragEvent) => event.dataTransfer.types.includes(DRAG_TYPE);

  const onDragOver = (event: DragEvent, target: DropTarget) => {
    if (!acceptsDrag(event)) return;
    event.preventDefault();
    event.stopPropagation();
    event.dataTransfer.dropEffect = "move";
    setDropTarget(target);
  };

  const onDrop = async (event: DragEvent) => {
    const target = dropTarget;
    setDropTarget(null);
    if (!acceptsDrag(event) || target === null) return;
    event.preventDefault();
    event.stopPropagation();
    const payload = parsedOrNull(isDragPayload, event.dataTransfer.getData(DRAG_TYPE));
    if (payload === null) return;
    if (payload.kind === "reference") {
      const targetClassIndex = target.kind === "end" ? null : target.classIndex;
      if (targetClassIndex !== null && targetClassIndex !== payload.classIndex) {
        await run(() => api.moveReference(payload.classIndex, payload.name, payload.digest, targetClassIndex));
      }
      return;
    }
    switch (target.kind) {
      case "into-class": {
        const entry = classes[target.classIndex];
        if (entry === undefined || target.classIndex === payload.classIndex) return;
        await run(() => api.movePhrase(payload.classIndex, payload.phraseIndex, target.classIndex, entry.phrases.length));
        expand(entry.name);
        break;
      }
      case "before-phrase":
        await run(() => api.movePhrase(payload.classIndex, payload.phraseIndex, target.classIndex, target.phraseIndex));
        break;
      case "before-class":
        await run(() => api.movePhrase(payload.classIndex, payload.phraseIndex, null, target.classIndex));
        break;
      case "end":
        await run(() => api.movePhrase(payload.classIndex, payload.phraseIndex, null, classes.length));
        break;
      default: {
        const unknown: never = target;
        throw new TypeError(`Unknown drop target: ${JSON.stringify(unknown)}`);
      }
    }
  };

  return { dropTarget, clearDropTarget: () => setDropTarget(null), onDragStart, onDragOver, onDrop };
}
