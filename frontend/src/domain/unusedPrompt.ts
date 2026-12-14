import type { ModelState, QueryKindValue } from "@/api/types";

export type UnusedPromptKind = Exclude<QueryKindValue, "text">;

type ModelUse = Readonly<Pick<ModelState, "families" | "family" | "usage">> & {
  readonly selection: Readonly<Pick<ModelState["selection"], "preset_name">>;
};

const MODELS_READING: Readonly<Record<UnusedPromptKind, string>> = {
  visual: "needs OWL-ViT or YOLOE",
  exemplar: "needs SAM 3",
  mark: "needs SAM, SAM 2, EdgeTAM or SAM 3 original",
};

/**
 * Why a kind of prompt the chosen model does not read now is left out: the setting to change when the model reads it
 * in another use, else the models reading it.
 */
export function unusedPromptReasonOf(kind: UnusedPromptKind, { families, family, usage, selection }: ModelUse): string {
  const preset = families
    .find((entry) => entry.value === family)
    ?.presets.find((entry) => entry.name === selection.preset_name);
  if (usage !== null && preset?.query_kinds.includes(kind) === true) {
    if (usage.target === "everything") return "not used when Target is Everything";
    if (usage.is_tracking) return "not used with Track objects";
  }
  return MODELS_READING[kind];
}
