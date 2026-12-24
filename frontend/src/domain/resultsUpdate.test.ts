import { describe, expect, it } from "vitest";
import type { ResultPicture, ResultsUpdate } from "@/api/types";
import { updatedResults } from "./resultsUpdate";

function picture(path: string, frame: number | null, outdated: string | null = null): ResultPicture {
  return { path, name: path, frame, seconds: null, width: 4, height: 3, outdated, is_file_changed: false, scores: [], findings: [] };
}

const HELD: ResultsUpdate = {
  profile_key: "owl",
  task: "detection",
  revision: "run.3",
  since: null,
  paths: ["a.png", "clip.mp4", "c.png"],
  pictures: [picture("a.png", null), picture("clip.mp4", 0), picture("clip.mp4", 8)],
};

function changes(revision: string, pictures: ResultPicture[], since = HELD.revision): ResultsUpdate {
  return { ...HELD, revision, since, paths: null, pictures };
}

describe("updatedResults", () => {
  it("takes a whole table as it is", () => {
    const whole: ResultsUpdate = { ...HELD, revision: "other.1", pictures: [] };
    expect(updatedResults(HELD, whole)).toBe(whole);
  });

  it("keeps the held table when nothing changed", () => {
    expect(updatedResults(HELD, changes(HELD.revision, []))).toBe(HELD);
  });

  it("puts changed pictures in place and keeps the others", () => {
    const changed = picture("clip.mp4", 0, "classes");
    const updated = updatedResults(HELD, changes("run.4", [changed]));
    expect(updated).toEqual({ ...HELD, revision: "run.4", pictures: [HELD.pictures[0], changed, HELD.pictures[2]] });
    expect(updated?.pictures[0]).toBe(HELD.pictures[0]);
  });

  it("puts new pictures in file and frame order", () => {
    const added = [picture("c.png", null), picture("clip.mp4", 4)];
    const updated = updatedResults(HELD, changes("run.4", added));
    expect(updated?.pictures.map(({ path, frame }) => [path, frame])).toEqual([
      ["a.png", null],
      ["clip.mp4", 0],
      ["clip.mp4", 4],
      ["clip.mp4", 8],
      ["c.png", null],
    ]);
    expect(updated?.since).toBeNull();
    expect(updated?.paths).toBe(HELD.paths);
  });

  it("needs the whole table when the changes follow another one", () => {
    expect(updatedResults(HELD, changes("run.9", [], "run.2"))).toBeNull();
    expect(updatedResults(null, changes("run.4", []))).toBeNull();
  });
});
