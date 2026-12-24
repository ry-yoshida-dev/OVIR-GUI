import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, errorMessage, FORBIDDEN_STATUS, onEdited, SHOW_URL } from "@/api/client";
import { isServerEvent } from "@/api/payloadGuards";
import type { ResultsPayload, ResultsUpdate, StateUpdate, WorkspaceState } from "@/api/types";
import { FollowingValue } from "@/domain/followingValue";
import { parsedOrNull } from "@/domain/guards";
import { RateLimitedLoader } from "@/domain/rateLimitedLoader";
import { updatedResults } from "@/domain/resultsUpdate";
import { updatedState } from "@/domain/stateUpdate";

export type ConnectionState = "connecting" | "open" | "closed";

export interface Notice {
  readonly id: number;
  readonly title: string;
  readonly message: string;
}

export interface Workspace {
  readonly state: WorkspaceState | null;
  readonly results: ResultsPayload | null;
  readonly resultsVersion: number;
  readonly connection: ConnectionState;
  /** Why the last state or results could not be loaded, until a retry succeeds. */
  readonly loadError: string | null;
  /** Why the server no longer accepts this page, e.g. as it was started again; null while it does. */
  readonly refusal: string | null;
  readonly classSetsVersion: number;
  readonly notices: readonly Notice[];
  readonly dismissNotice: (id: number) => void;
  /** Adds a notice raised in the browser; one with the same text as a notice shown is left out. */
  readonly addNotice: (title: string, message: string) => void;
}

const RECONNECT_MILLISECONDS = 1500;

/**
 * Keeps the state and the results of the server, loaded again whenever the server says that they changed.
 */
export function useWorkspace(): Workspace {
  const [state, setState] = useState<WorkspaceState | null>(null);
  const [results, setResults] = useState<ResultsPayload | null>(null);
  const [resultsVersion, setResultsVersion] = useState(0);
  const [connection, setConnection] = useState<ConnectionState>("connecting");
  const [stateError, setStateError] = useState<string | null>(null);
  const [resultsError, setResultsError] = useState<string | null>(null);
  const [refusal, setRefusal] = useState<string | null>(null);
  const [classSetsVersion, setClassSetsVersion] = useState(0);
  const [notices, setNotices] = useState<readonly Notice[]>([]);
  const noticeCounter = useRef(0);

  const dismissNotice = useCallback((id: number) => {
    setNotices((current) => current.filter((notice) => notice.id !== id));
  }, []);

  const addNotice = useCallback((title: string, message: string) => {
    noticeCounter.current += 1;
    const id = noticeCounter.current;
    setNotices((current) =>
      current.some((notice) => notice.title === title && notice.message === message)
        ? current
        : [...current, { id, title, message }],
    );
  }, []);

  useEffect(() => {
    let shown: ResultsPayload | null = null;
    const shownResults = new FollowingValue<ResultsPayload>((loaded) => {
      if (loaded === shown) return;
      shown = loaded;
      setResults(loaded);
      setResultsVersion((version) => version + 1);
    });
    // Likewise only the open files whose entry changed come with the state.
    let heldState: StateUpdate | null = null;
    const stateLoader = new RateLimitedLoader({
      load: async () => {
        shownResults.startLeader();
        const update = await api.state(heldState?.media_revision ?? null);
        heldState = updatedState(heldState, update) ?? (await api.state(null));
        return heldState;
      },
      onLoaded: (loaded) => {
        setState(loaded);
        setStateError(null);
        shownResults.settleLeader(!stateLoader.isOutdated);
      },
      onFailed: (error) => setStateError(errorMessage(error)),
    });
    // Only the pictures that changed since the held table come during a job, rather than thousands every second.
    let held: ResultsUpdate | null = null;
    const resultsLoader = new RateLimitedLoader({
      load: async () => {
        shownResults.startFollower();
        const update = await api.results(held?.revision ?? null);
        held = updatedResults(held, update) ?? (await api.results(null));
        return held;
      },
      onLoaded: (loaded) => {
        shownResults.settleFollower(loaded, stateLoader.isSettled);
        setResultsError(null);
      },
      onFailed: (error) => setResultsError(errorMessage(error)),
    });
    // What the user just did shows without the delay that limits the loads during a job. Showing a picture changes
    // the state only, and playback does it many times a second.
    const stopListening = onEdited((url) => {
      stateLoader.expedite();
      if (url !== SHOW_URL) resultsLoader.expedite();
    });

    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let isDisposed = false;
    const loadAll = () => {
      for (const loader of [stateLoader, resultsLoader]) {
        loader.request();
        loader.expedite();
      }
      setClassSetsVersion((version) => version + 1);
    };
    // A refused connection looks like one to a stopped server; only an ordinary request is told why.
    const askWhyRefused = async () => {
      const reason = await api.embedding().then(
        () => null,
        (error: unknown) => (error instanceof ApiError && error.status === FORBIDDEN_STATUS ? error.message : null),
      );
      if (!isDisposed) setRefusal(reason);
    };
    const connect = () => {
      let isOpened = false;
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(`${protocol}//${window.location.host}/api/events`);
      setConnection("connecting");
      socket.onopen = () => {
        isOpened = true;
        setConnection("open");
        setRefusal(null);
        loadAll();
      };
      socket.onmessage = (message: MessageEvent<unknown>) => {
        const event =
          typeof message.data === "string"
            ? parsedOrNull(isServerEvent, message.data)
            : null;
        if (event === null) {
          loadAll();
          return;
        }
        switch (event.type) {
          case "changed":
            if (event.topics.includes("state")) stateLoader.request();
            if (event.topics.includes("results")) resultsLoader.request();
            if (event.topics.includes("class_sets"))
              setClassSetsVersion((version) => version + 1);
            break;
          case "notice":
            addNotice(event.title, event.message);
            break;
          default: {
            const unexpected: never = event;
            throw new TypeError(`Unexpected server event: ${JSON.stringify(unexpected)}`);
          }
        }
      };
      socket.onclose = () => {
        if (isDisposed) return;
        setConnection("closed");
        if (!isOpened) void askWhyRefused();
        retryTimer = window.setTimeout(connect, RECONNECT_MILLISECONDS);
      };
    };
    connect();
    return () => {
      isDisposed = true;
      stopListening();
      stateLoader.dispose();
      resultsLoader.dispose();
      window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, [addNotice]);

  return {
    state,
    results,
    resultsVersion,
    connection,
    loadError: stateError ?? resultsError,
    refusal,
    classSetsVersion,
    notices,
    dismissNotice,
    addNotice,
  };
}
