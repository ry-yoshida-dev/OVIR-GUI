import { useCallback, useEffect, useEffectEvent, useRef, useState } from "react";
import { api } from "@/api/client";
import { EmbedBridge, type EmbedHandlers, type EmbedNotice } from "@/domain/embedBridge";

const FIRST_RETRY_MILLISECONDS = 1000;
const MAXIMUM_RETRY_MILLISECONDS = 10000;

export interface EmbedBridgeState {
  /** Whether a parent page embeds the app and the bridge to it is running. */
  readonly isEmbedded: boolean;
  /** Sends a notice to the parent page; does nothing until the bridge runs. */
  readonly notify: (notice: EmbedNotice) => void;
}

/** Starts the bridge to a parent page that embeds the app, retrying until the server answers. */
export function useEmbedBridge(handlers: EmbedHandlers): EmbedBridgeState {
  const open = useEffectEvent((paths: readonly string[], shownPath: string | null) => handlers.open(paths, shownPath));
  const show = useEffectEvent((path: string, frame: number | null) => handlers.show(path, frame));
  const close = useEffectEvent((paths: readonly string[]) => handlers.close(paths));
  const results = useEffectEvent((paths: readonly string[] | null) => handlers.results(paths));
  const bridge = useRef<EmbedBridge | null>(null);
  const [isEmbedded, setIsEmbedded] = useState(false);

  useEffect(() => {
    if (window.parent === window) return;
    let isDisposed = false;
    const delegate: EmbedHandlers = {
      open: (paths, shownPath) => open(paths, shownPath),
      show: (path, frame) => show(path, frame),
      close: (paths) => close(paths),
      results: (paths) => results(paths),
    };
    let retryTimer: number | undefined;
    // The parent page waits for the bridge to announce itself, so a failed first request is tried again.
    const begin = (delayMilliseconds: number) => {
      api
        .embedding()
        .then(({ parent_origins: origins }) => {
          if (isDisposed || origins.length === 0) return;
          const started = new EmbedBridge(window.parent, origins, delegate);
          started.start();
          bridge.current = started;
          setIsEmbedded(true);
        })
        .catch(() => {
          if (isDisposed) return;
          retryTimer = window.setTimeout(
            () => begin(Math.min(delayMilliseconds * 2, MAXIMUM_RETRY_MILLISECONDS)),
            delayMilliseconds,
          );
        });
    };
    begin(FIRST_RETRY_MILLISECONDS);
    return () => {
      isDisposed = true;
      window.clearTimeout(retryTimer);
      bridge.current?.stop();
      bridge.current = null;
      setIsEmbedded(false);
    };
  }, []);

  const notify = useCallback((notice: EmbedNotice) => {
    bridge.current?.notify(notice);
  }, []);
  return { isEmbedded, notify };
}
