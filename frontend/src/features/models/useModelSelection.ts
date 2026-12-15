import { useCallback, useMemo } from "react";
import { api } from "@/api/client";
import type {
  LicenseEntry,
  ModelSelection,
  ModelState,
  SegmentationTargetValue,
  WorkspaceState,
} from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";
import { useDraftValue } from "@/behaviors/useDraftValue";
import { modelWithSelection } from "@/domain/modelSettings";
import { useHubAccessGate } from "./useHubAccessGate";
import { useLicenseGate } from "./useLicenseGate";

export interface ModelSelector {
  /** The model with the settings the user just changed, while the server takes them over. */
  readonly model: ModelState | null;
  readonly selectPreset: (family: string, presetName: string) => Promise<void>;
  readonly selectUsage: (target: SegmentationTargetValue, isTracking: boolean | null) => Promise<void>;
  readonly changeSettings: (update: Partial<ModelSelection>) => void;
}

const NO_LICENSES: LicenseEntry[] = [];

/**
 * Switches the model, its preset or its settings once every license the choice needs is accepted and its weights can
 * be downloaded.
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
  const commitSelection = useCallback(
    async (selection: ModelSelection): Promise<boolean> => {
      const boxDetector = state?.model.box_detectors.find(
        (entry) => entry.label === selection.box_detector_label,
      );
      return (
        (await ensureLicenses(boxDetector?.licenses ?? [])) &&
        (await ensureHubAccess(boxDetector === undefined ? [] : [boxDetector.weights_path])) &&
        (await call(() => api.selectModel(selection)))
      );
    },
    [state, ensureLicenses, ensureHubAccess, call],
  );
  const serverModel = state?.model ?? null;
  const serverSelection = serverModel?.selection ?? null;
  const {
    value: selection,
    isDraft,
    change,
    flush,
  } = useDraftValue(serverSelection, {
    scope: JSON.stringify([state?.task.value, serverSelection?.backend, serverSelection?.preset_name]),
    onCommit: commitSelection,
  });
  const model = useMemo(
    () =>
      serverModel !== null && selection !== null && isDraft
        ? modelWithSelection(serverModel, selection)
        : serverModel,
    [serverModel, selection, isDraft],
  );

  const changeSettings = useCallback(
    (update: Partial<ModelSelection>) => {
      if (selection !== null) change({ ...selection, ...update });
    },
    [selection, change],
  );
  const selectPreset = useCallback(
    async (family: string, presetName: string) => {
      const preset = state?.model.families
        .find((entry) => entry.value === family)
        ?.presets.find((entry) => entry.name === presetName);
      await flush();
      if (
        (await ensureLicenses(preset?.licenses ?? [])) &&
        (await ensureHubAccess(preset === undefined ? [] : [preset.weights_path]))
      )
        await call(() => api.selectPreset(family, presetName));
    },
    [state, ensureLicenses, ensureHubAccess, call, flush],
  );
  const selectUsage = useCallback(
    async (target: SegmentationTargetValue, isTracking: boolean | null) => {
      await flush();
      await call(() => api.selectUsage(target, isTracking));
    },
    [call, flush],
  );
  return { model, selectPreset, selectUsage, changeSettings };
}
