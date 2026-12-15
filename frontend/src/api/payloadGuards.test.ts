import { describe, expect, it } from "vitest";
import {
  isExportPlan,
  isFramePayload,
  isObjectDocument,
  isResults,
  isStatistics,
  isTimeline,
  isVideoFrames,
  isWorkspaceState,
} from "@/api/payloadGuards";
import { checked, type Guard } from "@/domain/guards";

/** Replies of the server recorded by its own tests; they show when a guard and the server disagree. */
const RECORDED = import.meta.glob<object>("../../../tests/golden/*.json", {
  eager: true,
  import: "default",
});

/** Parts that differ between runs are recorded as a placeholder; these stand in for the ones that are not text. */
const STAND_INS: Readonly<Record<string, unknown>> = {
  devices: [],
  precisions: [],
  is_installed: true,
};

const GUARD_OF_SUFFIX: readonly (readonly [string, Guard<unknown>])[] = [
  ["_state", isWorkspaceState],
  ["_results", isResults],
  ["_statistics", isStatistics],
  ["_timeline", isTimeline],
  ["_objects", isObjectDocument],
  ["_video_frames", isVideoFrames],
  ["_frame_image", isFramePayload],
  ["_frame_video", isFramePayload],
  ["export_plan", isExportPlan],
];

function withStandIns(document: object): object {
  const replaced = JSON.parse(JSON.stringify(document), (key, value: unknown) =>
    value === "<volatile>" && key in STAND_INS ? STAND_INS[key] : value,
  ) as object;
  // The version of a whole document is a number, the version of a picture is text.
  return "version" in replaced ? { ...replaced, version: 1 } : replaced;
}

const recordedReplies = Object.entries(RECORDED).flatMap(([path, document]) => {
  const name = path.slice(path.lastIndexOf("/") + 1, -".json".length);
  const guard = GUARD_OF_SUFFIX.find(
    ([suffix]) => name.endsWith(suffix) && name !== "export_cropped_objects",
  )?.[1];
  return guard === undefined ? [] : [{ name, guard, document }];
});

describe("replies recorded from the server", () => {
  it("cover every guarded kind", () => {
    for (const [suffix] of GUARD_OF_SUFFIX)
      expect(recordedReplies.some(({ name }) => name.endsWith(suffix))).toBe(true);
  });

  it.each(recordedReplies)("accepts $name", ({ name, guard, document }) => {
    expect(() => checked(guard, withStandIns(document), name)).not.toThrow();
  });

  it("names the place of a field of another type", () => {
    const state = recordedReplies.find(({ name }) => name === "closed_state");
    expect(() =>
      checked(isWorkspaceState, { ...withStandIns(state!.document), media: "none" }, "GET /api/state"),
    ).toThrow("Unexpected data from GET /api/state at media");
  });
});
