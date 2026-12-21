import { useCallback } from "react";
import { attempt, errorMessage } from "@/api/client";
import type { ActionReply } from "@/api/types";
import { reportError, takeOrigin } from "./errorReports";

export type Call = (action: () => Promise<unknown>) => Promise<boolean>;

export type RunAction = (
  action: (isSkippingApproved: boolean) => Promise<ActionReply>,
) => Promise<boolean>;

/** Asks whether to go on with what the server asked approval for, given its message; true goes on. */
export type Approve = (message: string) => Promise<boolean>;

export interface ActionRunner {
  readonly call: Call;
  readonly runAction: RunAction;
}

/**
 * Runs requests to the server, showing their errors beside the control that started them. An action the server holds
 * back for approval runs again, skipping what needed it, once `approve` agrees.
 */
export function useActionRunner(approve: Approve): ActionRunner {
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
          if (!(await approve(reply.message))) return false;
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
    [approve],
  );
  return { call, runAction };
}
