import { describe, expect, it } from "vitest";
import { inferenceProgressOf } from "./inferenceProgress";

const running = { title: "Infer All", processed_count: 3, total_count: 12 };
const background = { title: "Auto inference: a.png", processed_count: 1, total_count: 4 };

describe("inferenceProgressOf", () => {
  it("is null while no inference runs, even when an export is written", () => {
    expect(inferenceProgressOf({ activity: "Writing COCO ...", progress: null, background_progress: null })).toBeNull();
  });

  it("tells what is going on until the first pictures are done", () => {
    const progress = { ...running, processed_count: 0 };
    expect(inferenceProgressOf({ activity: "Loading model ...", progress, background_progress: null })).toEqual({
      label: "Loading model ...",
      count: null,
      fraction: null,
      isBackground: false,
    });
    expect(inferenceProgressOf({ activity: "", progress, background_progress: null })?.label).toBe("Infer All");
  });

  it("counts the finished pictures", () => {
    expect(inferenceProgressOf({ activity: "", progress: running, background_progress: background })).toEqual({
      label: "Infer All",
      count: "3/12",
      fraction: 0.25,
      isBackground: false,
    });
  });

  it("shows the automatic inference when the user asked for none", () => {
    const shown = inferenceProgressOf({ activity: "", progress: null, background_progress: background });
    expect(shown).toMatchObject({ count: "1/4", isBackground: true });
  });
});
