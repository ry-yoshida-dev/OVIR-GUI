import type { QueryKindValue } from "@/api/types";

export type PromptInputKind = "everything" | QueryKindValue | "video";

export interface PromptInput {
  readonly kind: PromptInputKind;
  readonly label: string;
  readonly hint: string;
}

export interface PromptCapabilities {
  readonly query_kinds: readonly QueryKindValue[];
  readonly is_everything_supported: boolean;
  readonly is_tracking_supported: boolean;
}

const PROMPT_INPUTS: PromptInput[] = [
  {
    kind: "everything",
    label: "Everything",
    hint: "Every region of the picture is segmented; no classes are needed",
  },
  {
    kind: "text",
    label: "Text prompts",
    hint: "Classes are found from their text prompts",
  },
  {
    kind: "visual",
    label: "Example images",
    hint: "Classes are found from example images with boxes around the objects",
  },
  {
    kind: "exemplar",
    label: "Exemplar boxes",
    hint: "Boxes drawn on a picture show (+) or exclude (−) a class there",
  },
  {
    kind: "mark",
    label: "Clicks and boxes",
    hint: "Clicks and boxes drawn on a picture mark each object",
  },
  {
    kind: "video",
    label: "Video tracking",
    hint: "Objects are followed from frame to frame through a video",
  },
];

export function promptInputKindsOf(
  model: PromptCapabilities,
): Set<PromptInputKind> {
  const kinds = new Set<PromptInputKind>(model.query_kinds);
  if (model.is_everything_supported) kinds.add("everything");
  if (model.is_tracking_supported) kinds.add("video");
  return kinds;
}

/**
 * The inputs accepted by any of the models, in a fixed order so they can head table columns.
 */
export function promptInputsAcross(
  models: readonly PromptCapabilities[],
): PromptInput[] {
  const kinds = new Set(
    models.flatMap((model) => [...promptInputKindsOf(model)]),
  );
  return PROMPT_INPUTS.filter((input) => kinds.has(input.kind));
}
