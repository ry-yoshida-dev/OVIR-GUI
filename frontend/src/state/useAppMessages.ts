import { useCallback, useEffect, useState } from "react";
import type { StatusMessage } from "@/api/types";

interface PassingMessage {
  readonly text: string;
}

export interface AppMessages {
  /** What just happened; null once it was shown for a while. */
  readonly passing: string | null;
  /** Problem shown until it is dismissed. */
  readonly warning: string | null;
  /** Shows a message raised in the browser for a while. */
  readonly report: (text: string) => void;
  /** Shows a problem raised in the browser until it is dismissed. */
  readonly warn: (text: string) => void;
  readonly dismissWarning: () => void;
}

export const PASSING_MESSAGE_MILLISECONDS = 7000;

/**
 * Messages of the server and the browser: those in passing are shown for a while, warnings until they are dismissed.
 */
export function useAppMessages(
  status: StatusMessage | null,
  serverWarning: StatusMessage | null,
  dismissServerWarning: (serial: number) => void,
): AppMessages {
  const [passing, setPassing] = useState<PassingMessage | null>(null);
  const [browserWarning, setBrowserWarning] = useState<string | null>(null);
  const [shownSerial, setShownSerial] = useState<number | null>(null);

  if (status !== null && status.serial !== shownSerial) {
    setShownSerial(status.serial);
    setPassing(status.is_warning || status.message === "" ? null : { text: status.message });
  }

  useEffect(() => {
    if (passing === null) return;
    const timer = window.setTimeout(() => setPassing(null), PASSING_MESSAGE_MILLISECONDS);
    return () => window.clearTimeout(timer);
  }, [passing]);

  const report = useCallback((text: string) => setPassing({ text }), []);
  const serverWarningSerial = serverWarning?.serial ?? null;
  const dismissWarning = useCallback(() => {
    if (browserWarning !== null) setBrowserWarning(null);
    else if (serverWarningSerial !== null) dismissServerWarning(serverWarningSerial);
  }, [browserWarning, serverWarningSerial, dismissServerWarning]);

  return {
    passing: passing?.text ?? null,
    warning: browserWarning ?? serverWarning?.message ?? null,
    report,
    warn: setBrowserWarning,
    dismissWarning,
  };
}
