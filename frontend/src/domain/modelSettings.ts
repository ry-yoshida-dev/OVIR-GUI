import type { ModelSelection, ModelState } from "@/api/types";

/**
 * The model with another selection of the same preset, as the server will show it; settings left to the preset take
 * its defaults.
 */
export function modelWithSelection(
  model: ModelState,
  selection: ModelSelection,
): ModelState {
  return {
    ...model,
    selection,
    text_templates:
      model.text_templates === null
        ? null
        : (selection.text_templates ?? model.text_templates),
    aggregation:
      model.aggregation === null
        ? null
        : (selection.aggregation ?? model.default_aggregation),
  };
}
