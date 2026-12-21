import { type ReactNode, useMemo, useState } from "react";
import { api } from "@/api/client";
import type { ModelSelection, ModelState, SegmentationTargetValue } from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";
import { useDraftValue } from "@/behaviors/useDraftValue";
import { RenderErrorBoundary } from "@/components/RenderErrorBoundary";
import { ModelLibraryDialog } from "./ModelLibraryDialog";
import { SegmentationUsageFields } from "./SegmentationUsageFields";
import { AggregationField } from "@/features/aggregation/AggregationField";
import { TemplateField } from "@/features/prompt-templates/TemplateField";
import type { TemplateChoice } from "@/features/prompt-templates/TemplatePanel";
import "./Models.css";

interface ModelPanelProps {
  readonly model: ModelState;
  /** Why the fields cannot be changed now; null while they can. */
  readonly disabledReason: string | null;
  readonly examplePrompt: string;
  readonly call: Call;
  readonly onSelectPreset: (family: string, presetName: string) => void;
  readonly onSelectUsage: (target: SegmentationTargetValue, isTracking: boolean | null) => void;
  readonly onSettingsChange: (update: Partial<ModelSelection>) => void;
}

export function ModelPanel({
  model,
  disabledReason,
  examplePrompt,
  call,
  onSelectPreset,
  onSelectUsage,
  onSettingsChange,
}: ModelPanelProps): ReactNode {
  const [isLibraryOpen, setIsLibraryOpen] = useState(false);
  const isDisabled = disabledReason !== null;
  const selection = model.selection;
  const { saved_templates: savedTemplates, text_templates: usedTemplates } = model;
  const committedTemplates = useMemo<TemplateChoice | null>(
    () => (usedTemplates === null ? null : { saved: savedTemplates, inUse: usedTemplates }),
    [savedTemplates, usedTemplates],
  );
  const { value: templates, change: changeTemplates } = useDraftValue(committedTemplates, {
    scope: `${model.family}/${selection.preset_name}`,
    onCommit: async ({ saved, inUse }, known) => {
      if (known === null || saved.join("\n") !== known.saved.join("\n")) {
        if (!(await call(() => api.setTextTemplates(saved)))) return false;
      }
      if (known === null || inUse.join("\n") !== known.inUse.join("\n"))
        onSettingsChange({ text_templates: inUse });
      return true;
    },
  });
  return (
    <div
      className={isDisabled ? "model-panel waits-for-job" : "model-panel"}
      title={disabledReason ?? undefined}
    >
      <div className="form-grid">
        <span>Backend / Preset</span>
        <button
          className="model-picker"
          disabled={isDisabled}
          title={`${model.weights_path}\nClick to compare and choose models`}
          onClick={() => setIsLibraryOpen(true)}
        >
          <span className="model-picker-name">
            <span className="small muted">{model.family}</span>
            <span>{selection.preset_name}</span>
          </span>
          <span className="model-picker-chevron" aria-hidden>
            ›
          </span>
        </button>
        {model.usage !== null && (
          <SegmentationUsageFields usage={model.usage} isDisabled={isDisabled} onChange={onSelectUsage} />
        )}
        {templates !== null && (
          <>
            <span>Templates</span>
            <TemplateField
              templates={templates.inUse}
              savedTemplates={templates.saved}
              examplePrompt={examplePrompt}
              isDisabled={isDisabled}
              onChange={changeTemplates}
            />
          </>
        )}
        {model.aggregation !== null && model.default_aggregation !== null && model.score_activation !== null && (
          <>
            <span>Aggregation</span>
            <AggregationField
              steps={model.aggregation}
              defaultSteps={model.default_aggregation}
              methods={model.aggregation_methods}
              activation={model.score_activation}
              isDisabled={isDisabled}
              onChange={(steps) => onSettingsChange({ aggregation: steps })}
            />
          </>
        )}
      </div>
      {isLibraryOpen && (
        <RenderErrorBoundary subject="The models" dialog={{ title: "Models", onClose: () => setIsLibraryOpen(false) }}>
          <ModelLibraryDialog
            model={model}
            call={call}
            onSelectPreset={onSelectPreset}
            onClose={() => setIsLibraryOpen(false)}
          />
        </RenderErrorBoundary>
      )}
    </div>
  );
}
