import { describe, expect, it } from "vitest";
import type { PresetEntry, QueryKindValue, SegmentationTargetValue, SegmentationUsage } from "@/api/types";
import { unusedPromptReasonOf } from "@/domain/unusedPrompt";

const preset = (name: string, queryKinds: QueryKindValue[]): PresetEntry => ({
  name,
  label: name,
  licenses: [],
  weights_path: name,
  query_kinds: queryKinds,
  is_everything_supported: true,
  is_tracking_supported: true,
  benchmark: null,
});

const usageOf = (target: SegmentationTargetValue, isTracking: boolean): SegmentationUsage => ({
  target,
  is_tracking: isTracking,
  targets: [],
  is_tracking_available: true,
});

const families = [
  { value: "sam2", presets: [preset("hiera_tiny", ["mark", "text"])] },
  { value: "sam3", presets: [preset("original", ["exemplar", "mark", "text", "visual"]), preset("litetext_s0", ["exemplar", "text", "visual"])] },
];

const sam2 = { families, family: "sam2", selection: { preset_name: "hiera_tiny" } };
const sam3 = { families, family: "sam3", selection: { preset_name: "original" } };

describe("unusedPromptReasonOf", () => {
  it("names the target when the model reads the prompt for another one", () => {
    const usage = usageOf("everything", false);
    expect(unusedPromptReasonOf("mark", { ...sam2, usage })).toBe("not used when Target is Everything");
    expect(unusedPromptReasonOf("visual", { ...sam3, usage })).toBe("not used when Target is Everything");
  });

  it("names tracking when the model reads the prompt without it", () => {
    expect(unusedPromptReasonOf("exemplar", { ...sam3, usage: usageOf("all_matches", true) })).toBe(
      "not used with Track objects",
    );
  });

  it("names the models reading the prompt when the chosen one never does", () => {
    expect(unusedPromptReasonOf("exemplar", { ...sam2, usage: usageOf("everything", false) })).toBe("needs SAM 3");
    const litetext = { ...sam3, selection: { preset_name: "litetext_s0" }, usage: usageOf("all_matches", false) };
    expect(unusedPromptReasonOf("mark", litetext)).toBe("needs SAM, SAM 2, EdgeTAM or SAM 3 original");
    expect(unusedPromptReasonOf("visual", { ...sam2, usage: null })).toBe("needs OWL-ViT or YOLOE");
  });
});
