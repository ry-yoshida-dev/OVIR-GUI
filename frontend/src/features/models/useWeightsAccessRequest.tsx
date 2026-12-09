import { useEffect, useRef } from "react";
import { api, errorMessage } from "@/api/client";
import { useDialogs } from "@/components/DialogHost";
import { HubAccessDialog } from "./HubAccessDialog";

/**
 * Asks to log in to Hugging Face when recognition stopped before loading a model whose weights need it, e.g. a model
 * chosen in an earlier session; recognition goes on once the weights can be downloaded, and stays paused otherwise.
 */
export function useWeightsAccessRequest(
  repository: string | null,
  report: (text: string) => void,
): void {
  const dialogs = useDialogs();
  const askedRepository = useRef<string | null>(null);
  useEffect(() => {
    if (repository === null || askedRepository.current === repository) return;
    askedRepository.current = repository;
    void (async () => {
      try {
        const access = await api.weightsAccess(repository);
        const isGranted =
          access.access === "granted" ||
          access.access === "unknown" ||
          (await dialogs.show<boolean>((done) => <HubAccessDialog initial={access} onDone={done} />));
        await (isGranted ? api.resumeAfterAccess() : api.declineAccess());
      } catch (error) {
        report(errorMessage(error));
      } finally {
        askedRepository.current = null;
      }
    })();
  }, [repository, dialogs, report]);
}
