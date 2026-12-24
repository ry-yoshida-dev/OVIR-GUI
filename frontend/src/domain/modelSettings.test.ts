import { describe, expect, it } from "vitest";
import type { AggregationStep, ModelSelection, ModelState } from "@/api/types";
import { modelWithSelection } from "./modelSettings";

const MEAN: AggregationStep[] = [{ unit: "prompt", timing: "similarity", method: "mean" }];
const MAX: AggregationStep[] = [{ unit: "prompt", timing: "similarity", method: "max" }];
const SELECTION: ModelSelection = {
  backend: "a",
  preset_name: "b",
  device: "cpu",
  precision: "fp32",
  confidence_threshold: 0.1,
  nms_iou_threshold: null,
  image_pooling: null,
  box_detector_label: null,
  tiling_grid_sizes: [],
  text_templates: null,
  aggregation: null,
  batch_size: 8,
  picture_long_side_limit: null,
};
const MODEL = {
  selection: SELECTION,
  text_templates: ["{}"],
  aggregation: MAX,
  default_aggregation: MEAN,
} as Partial<ModelState> as ModelState;

describe("modelWithSelection", () => {
  it("shows the templates and the aggregation of the selection", () => {
    const shown = modelWithSelection(MODEL, { ...SELECTION, text_templates: ["a {}"], aggregation: MAX });
    expect(shown.text_templates).toEqual(["a {}"]);
    expect(shown.aggregation).toBe(MAX);
  });

  it("falls back to the defaults", () => {
    const shown = modelWithSelection(MODEL, { ...SELECTION, batch_size: 4 });
    expect(shown.aggregation).toBe(MEAN);
    expect(shown.text_templates).toEqual(["{}"]);
    expect(shown.selection.batch_size).toBe(4);
  });

  it("keeps the settings of a model without templates or aggregation absent", () => {
    const shown = modelWithSelection({ ...MODEL, text_templates: null, aggregation: null }, SELECTION);
    expect(shown.text_templates).toBeNull();
    expect(shown.aggregation).toBeNull();
  });
});
