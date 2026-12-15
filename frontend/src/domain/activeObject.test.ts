import { describe, expect, it } from "vitest";
import type { MarkEntry, PicturePrompt } from "@/api/types";
import { type ActiveObject, listedObject, type MarkContent, settledObject } from "@/domain/activeObject";

const CONTENT: MarkContent = { class_name: "cat", positive_points: [[1, 2]], negative_points: [], box: null };

function markOf(objectId: number, content: MarkContent = CONTENT): MarkEntry {
  return { ...content, object_id: objectId };
}

function promptOf(path: string, frame: number | null, marks: readonly MarkEntry[], objectIds: number[] = []): PicturePrompt {
  return {
    path,
    frame,
    exemplars: [],
    marks,
    objects: objectIds.map((objectId) => ({ object_id: objectId, class_name: "cat", frames: [0] })),
    next_object_id: 10,
    can_undo: false,
    can_redo: false,
  };
}

const PICTURE = { path: "a.jpg", frame: null };

function created(objectId: number | null): ActiveObject {
  return { ...listedObject(1, PICTURE), handle: { objectId }, objectId, draft: CONTENT, isListed: false };
}

describe("settledObject", () => {
  it("keeps an object that the state lists", () => {
    const active = listedObject(1, PICTURE);
    expect(settledObject(active, promptOf("a.jpg", null, [markOf(1)]), false)).toBe(active);
  });

  it("lets an object go that was removed", () => {
    expect(settledObject(listedObject(1, PICTURE), promptOf("a.jpg", null, []), false)).toBeNull();
  });

  it("does not take the object with the same number on another picture", () => {
    expect(settledObject(listedObject(1, PICTURE), promptOf("b.jpg", null, [markOf(1)]), false)).toBeNull();
  });

  it("keeps a tracked object on the other frames of its video", () => {
    const active = listedObject(1, { path: "a.mp4", frame: 0 });
    const settled = settledObject(active, promptOf("a.mp4", 30, [], [1]), true);
    expect(settled?.picture).toEqual({ path: "a.mp4", frame: 30 });
    expect(settled?.objectId).toBe(1);
    expect(settledObject(active, promptOf("b.mp4", 0, [], [1]), true)).toBeNull();
  });

  it("waits for the picture it was chosen on to open, and only for that one", () => {
    const active = listedObject(1, PICTURE, { path: "b.jpg", frame: null });
    expect(settledObject(active, promptOf("b.jpg", null, [markOf(1)]), false)).toBe(active);
    expect(settledObject(active, promptOf("a.jpg", null, [markOf(1)]), false)?.openedFrom).toBeNull();
    expect(settledObject(active, promptOf("c.jpg", null, [markOf(1)]), false)).toBeNull();
  });

  it("keeps a new object and its edits until the state shows them", () => {
    for (const objectId of [null, 1]) {
      const active = created(objectId);
      expect(settledObject(active, promptOf("a.jpg", null, []), false)).toBe(active);
    }
    const older = settledObject(
      created(1),
      promptOf("a.jpg", null, [markOf(1, { ...CONTENT, positive_points: [] })]),
      false,
    );
    expect(older).toMatchObject({ isListed: true, draft: CONTENT });
    const shown = settledObject(created(1), promptOf("a.jpg", null, [markOf(1)]), false);
    expect(shown).toMatchObject({ isListed: true, draft: null });
  });
});
