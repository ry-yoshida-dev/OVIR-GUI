import { describe, expect, it } from "vitest";
import {
  isExportPlan,
  isFramePayload,
  isObjectDocument,
  isResults,
  isServerEvent,
  isShowReply,
  isStatistics,
  isTimeline,
  isVideoFrames,
  isWorkspaceState,
} from "@/api/payloadGuards";
import { checked, type Guard } from "@/domain/guards";
import { recordedReplies } from "@/testing/recordedReplies";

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
  ["show_reply", isShowReply],
  ["changed_event", isServerEvent],
];

/** Replies of the server recorded by its own tests; they show when a guard and the server disagree. */
const guardedReplies = [...recordedReplies()].flatMap(([name, document]) => {
  const guard = GUARD_OF_SUFFIX.find(
    ([suffix]) => name.endsWith(suffix) && name !== "export_cropped_objects",
  )?.[1];
  return guard === undefined ? [] : [{ name, guard, document }];
});

describe("replies recorded from the server", () => {
  it("cover every guarded kind", () => {
    for (const [suffix] of GUARD_OF_SUFFIX)
      expect(guardedReplies.some(({ name }) => name.endsWith(suffix))).toBe(true);
  });

  it.each(guardedReplies)("accepts $name", ({ name, guard, document }) => {
    expect(() => checked(guard, document, name)).not.toThrow();
  });

  it("names the place of a field of another type", () => {
    const state = guardedReplies.find(({ name }) => name === "closed_state");
    expect(() =>
      checked(isWorkspaceState, { ...state!.document, media: "none" }, "GET /api/state"),
    ).toThrow("Unexpected data from GET /api/state at media");
  });
});
