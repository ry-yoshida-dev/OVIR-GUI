import { useCallback } from "react";
import { attempt, errorMessage } from "@/api/client";
import type { ActionReply } from "@/api/types";
import { useDialogs } from "@/components/DialogHost";
import { reportError, takeOrigin } from "./errorReports";

export type Call = (action: () => Promise<unknown>) => Promise<boolean>;

export type RunAction = (
  action: (isSkippingApproved: boolean) => Promise<ActionReply>,
) => Promise<boolean>;

export interface ActionRunner {
  call: Call;
  runAction: RunAction;
}

/**
 * Runs requests to the server, showing their errors beside the control that started them, and asks before skipping
 * reference-only classes.
 */
export function useActionRunner(): ActionRunner {
  const dialogs = useDialogs();
  const call = useCallback<Call>((action) => {
    const origin = takeOrigin();
    return attempt(action, (message) => reportError(message, origin));
  }, []);
  const runAction = useCallback<RunAction>(
    async (action) => {
      const origin = takeOrigin();
      try {
        let reply = await action(false);
        if (reply.status === "needs_approval") {
          const isApproved = await dialogs.confirm({
            title: "Skip reference-only classes?",
            message: reply.message,
            confirmLabel: "Infer Without Them",
          });
          if (!isApproved) return false;
          reply = await action(true);
        }
        if (reply.status === "rejected") {
          reportError(reply.message, origin);
          return false;
        }
        return reply.status === "done";
      } catch (error) {
        reportError(errorMessage(error), origin);
        return false;
      }
    },
    [dialogs],
  );
  return { call, runAction };
}
