import { useCallback } from "react";
import { api } from "@/api/client";
import type {
  LicenseEntry,
  ModelSelection,
  SegmentationTargetValue,
  WorkspaceState,
} from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";
import { useHubAccessGate } from "./useHubAccessGate";
import { useLicenseGate } from "./useLicenseGate";

export interface ModelSelector {
  selectPreset: (family: string, presetName: string) => Promise<void>;
  selectUsage: (target: SegmentationTargetValue, isTracking: boolean | null) => Promise<void>;
  selectModel: (selection: ModelSelection) => Promise<void>;
}

const NO_LICENSES: LicenseEntry[] = [];

/**
 * Switches the model or its preset once every license the choice needs is accepted and its weights can be downloaded.
 */
export function useModelSelection(
  state: WorkspaceState | null,
  call: Call,
  report: (text: string) => void,
): ModelSelector {
  const ensureLicenses = useLicenseGate(
    state?.model.licenses ?? NO_LICENSES,
    report,
  );
  const ensureHubAccess = useHubAccessGate(report);
  const selectPreset = useCallback(
    async (family: string, presetName: string) => {
      const preset = state?.model.families
        .find((entry) => entry.value === family)
        ?.presets.find((entry) => entry.name === presetName);
      if (
        (await ensureLicenses(preset?.licenses ?? [])) &&
        (await ensureHubAccess(preset === undefined ? [] : [preset.weights_path]))
      )
        await call(() => api.selectPreset(family, presetName));
    },
    [state, ensureLicenses, ensureHubAccess, call],
  );
  const selectModel = useCallback(
    async (selection: ModelSelection) => {
      const boxDetector = state?.model.box_detectors.find(
        (entry) => entry.label === selection.box_detector_label,
      );
      if (
        (await ensureLicenses(boxDetector?.licenses ?? [])) &&
        (await ensureHubAccess(boxDetector === undefined ? [] : [boxDetector.weights_path]))
      )
        await call(() => api.selectModel(selection));
    },
    [state, ensureLicenses, ensureHubAccess, call],
  );
  const selectUsage = useCallback(
    async (target: SegmentationTargetValue, isTracking: boolean | null) => {
      await call(() => api.selectUsage(target, isTracking));
    },
    [call],
  );
  return { selectPreset, selectUsage, selectModel };
}
