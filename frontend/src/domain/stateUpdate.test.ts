import { describe, expect, it } from "vitest";
import type { MediaEntry, StateUpdate } from "@/api/types";
import { updatedState } from "./stateUpdate";

function entry(path: string, recognizedCount = 0): MediaEntry {
  return {
    path,
    name: path,
    kind: "image",
    state: recognizedCount > 0 ? "done" : "not_analyzed",
    expected_count: 1,
    recognized_count: recognizedCount,
    kept_count: 0,
    is_file_changed: false,
    results_revision: null,
    description: "",
    frame_count: null,
    fps: null,
    is_frame_rate_constant: true,
    version: null,
  };
}

/** Only the media list matters here; the rest of the state is carried over as it comes. */
function state(media: MediaEntry[], revision: string, since: string | null, activity = "idle"): StateUpdate {
  return { media, media_revision: revision, media_since: since, activity } as unknown as StateUpdate;
}

const HELD = state([entry("a.png"), entry("b.png"), entry("c.png")], "run.3", null);

describe("updatedState", () => {
  it("takes a state with every open file as it is", () => {
    const whole = state([entry("a.png")], "run.4", null);
    expect(updatedState(HELD, whole)).toBe(whole);
  });

  it("keeps the held media with the rest of a new state when no file changed", () => {
    const updated = updatedState(HELD, state([], "run.3", "run.3", "busy"));
    expect(updated?.media).toBe(HELD.media);
    expect(updated?.activity).toBe("busy");
    expect(updated?.media_since).toBeNull();
  });

  it("puts changed files in place and keeps the other entries", () => {
    const changed = entry("b.png", 1);
    const updated = updatedState(HELD, state([changed], "run.4", "run.3"));
    expect(updated?.media).toEqual([HELD.media[0], changed, HELD.media[2]]);
    expect(updated?.media[0]).toBe(HELD.media[0]);
    expect(updated?.media_revision).toBe("run.4");
  });

  it("keeps the held classes and review settings while they hold the same data", () => {
    const settings = (minimum: number) => ({
      classes: [{ name: "bird", phrases: ["a bird"] }],
      thresholds: { default_minimum: minimum, class_minimums: {}, prompt_minimums: {} },
      suppression: { is_enabled: true, overlap_threshold: 0.5, class_overlap_thresholds: {} },
    });
    const held = { ...HELD, ...settings(0.3) } as unknown as StateUpdate;
    const next = { ...state([], "run.3", "run.3"), ...settings(0.4) } as unknown as StateUpdate;
    const updated = updatedState(held, next);
    expect(updated?.classes).toBe(held.classes);
    expect(updated?.suppression).toBe(held.suppression);
    expect(updated?.thresholds).toBe(next.thresholds);
  });

  it("needs every file when the changes follow another media list", () => {
    expect(updatedState(HELD, state([], "run.9", "run.2"))).toBeNull();
    expect(updatedState(null, state([], "run.4", "run.3"))).toBeNull();
  });
});
