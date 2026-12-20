import { describe, expect, it } from "vitest";
import { busyReasonOf } from "./busyReason";

describe("busyReasonOf", () => {
  it("gives no reason while nothing runs", () => {
    expect(busyReasonOf({ is_busy: false, export_activity: "" })).toBeNull();
  });

  it("asks to wait for or cancel a running inference", () => {
    expect(busyReasonOf({ is_busy: true, export_activity: "" })).toBe("Wait for the inference to end, or cancel it");
  });

  it("asks to wait for an export while files are written", () => {
    expect(busyReasonOf({ is_busy: true, export_activity: "Writing COCO JSON…" })).toBe("Wait for the export to end");
  });
});
