import { describe, expect, it } from "vitest";
import type { TaskValue } from "@/api/types";
import { BOX_FINDING_COLUMNS, MASK_FINDING_COLUMNS, SCORE_COLUMNS } from "@/domain/resultColumns";
import { DEFAULT_TASK, TASK_ORDER, taskViewOf } from "@/domain/taskViews";

const TASKS: TaskValue[] = ["classification", "detection", "segmentation"];

describe("taskViewOf", () => {
  it.each(TASKS)("returns the view of %s", (task) => {
    expect(taskViewOf(task).task).toBe(task);
  });

  it("uses the score columns for classification and finding columns for the others", () => {
    expect(taskViewOf("classification").columns).toBe(SCORE_COLUMNS);
    expect(taskViewOf("detection").columns).toBe(BOX_FINDING_COLUMNS);
    expect(taskViewOf("segmentation").columns).toBe(MASK_FINDING_COLUMNS);
  });

  it("scores only classification and shows embedding tuning only there", () => {
    expect(TASKS.filter((task) => taskViewOf(task).isScoreBased)).toEqual(["classification"]);
    expect(TASKS.filter((task) => taskViewOf(task).isEmbeddingTuningShown)).toEqual(["classification"]);
  });

  it("draws boxes for detection, masks for segmentation and no shape for classification", () => {
    expect(taskViewOf("classification").findingShape).toBeNull();
    expect(taskViewOf("detection").findingShape).toBe("box");
    expect(taskViewOf("segmentation").findingShape).toBe("mask");
  });

  it("offers the gallery for every task", () => {
    expect(TASKS.every((task) => taskViewOf(task).isGalleryAvailable)).toBe(true);
  });

  it("names the status of a picture with nothing found", () => {
    expect(taskViewOf("classification").emptyPictureText).toBe("Low confidence");
    expect(taskViewOf("detection").emptyPictureText).toBe("Nothing found");
    expect(taskViewOf("segmentation").emptyPictureText).toBe("Nothing found");
  });
});

describe("TASK_ORDER", () => {
  it("lists every task once, including the default", () => {
    expect([...TASK_ORDER].sort()).toEqual([...TASKS].sort());
    expect(TASK_ORDER).toContain(DEFAULT_TASK);
  });
});
