import { describe, expect, it } from "vitest";
import type { ExportActivity } from "@/api/types";
import { busyReasonOf } from "./busyReason";

const EXPORTING: ExportActivity = {
  media: "image",
  title: "Copying",
  processed_count: 3,
  total_count: 10,
  is_cancelling: false,
};

describe("busyReasonOf", () => {
  it("gives no reason while nothing runs", () => {
    expect(busyReasonOf({ is_busy: false, export_progress: null })).toBeNull();
  });

  it("asks to wait for or cancel a running inference", () => {
    expect(busyReasonOf({ is_busy: true, export_progress: null })).toBe("Wait for the inference to end, or cancel it");
  });

  it("asks to wait for or cancel an export while files are written", () => {
    expect(busyReasonOf({ is_busy: true, export_progress: EXPORTING })).toBe("Wait for the export to end, or cancel it");
  });
});
