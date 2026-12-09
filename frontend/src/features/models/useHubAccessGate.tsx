import { useCallback } from "react";
import { api, errorMessage } from "@/api/client";
import type { WeightsAccessPayload } from "@/api/types";
import { useDialogs } from "@/components/DialogHost";
import { HubAccessDialog } from "./HubAccessDialog";

/**
 * Asks Hugging Face whether the weights can be downloaded before a model is used, and leads through logging in and
 * the owner's approval when they are shared on request. Weights whose access the hub cannot tell, e.g. offline, pass.
 */
export function useHubAccessGate(
  report: (text: string) => void,
): (weightsPaths: readonly string[]) => Promise<boolean> {
  const dialogs = useDialogs();
  return useCallback(
    async (weightsPaths: readonly string[]) => {
      for (const weightsPath of new Set(weightsPaths)) {
        let access: WeightsAccessPayload;
        try {
          access = await api.weightsAccess(weightsPath);
        } catch (error) {
          report(errorMessage(error));
          continue;
        }
        if (access.access === "granted" || access.access === "unknown") continue;
        const isGranted = await dialogs.show<boolean>((done) => (
          <HubAccessDialog initial={access} onDone={done} />
        ));
        if (!isGranted) return false;
      }
      return true;
    },
    [dialogs, report],
  );
}
