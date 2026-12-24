import { useEffect, useEffectEvent, useRef, useState } from "react";
import { ConnectionLostError } from "@/domain/connectionLostError";

interface AsyncResourceOptions<Value> {
  debounceMilliseconds?: number | ((previous: Value | null) => number);
  isStaleShown?: boolean;
  /** Loads naming the same queue run one at a time, the last one asked for following the one running. */
  queue?: string | null;
  /**
   * Delay after which a failed load is tried again while its key is still wanted. Without it only a load that failed
   * because the connection was lost is tried again.
   */
  retryMilliseconds?: number;
  initialValue?: Value;
  onLoaded?: (value: Value) => void;
  /** Told about every failure, but only once while the connection stays lost. */
  onError?: (error: unknown) => void;
}

const CONNECTION_RETRY_MILLISECONDS = 2000;

interface AccumulatedResourceOptions<Loaded, Value>
  extends AsyncResourceOptions<Value> {
  accumulate: (loaded: Loaded, previous: Value | null) => Value;
}

interface LoadedEntry<Value> {
  key: string;
  value: Value;
}

interface QueuedLoad {
  readonly queue: string;
  readonly serial: number;
}

function keepLoaded<Value>(loaded: Value): Value {
  return loaded;
}

/**
 * Loads whenever the key changes and folds every answer into the value loaded before. An answer that arrives after the
 * key moved on is still taken unless a later one already arrived, so keys changing faster than they load keep showing
 * progress. A null key clears the value without loading; otherwise the last value stays shown while the next one loads
 * unless isStaleShown is false.
 */
export function useAccumulatedResource<Loaded, Value>(
  key: string | null,
  load: (previous: Value | null) => Promise<Loaded>,
  {
    accumulate,
    debounceMilliseconds = 0,
    isStaleShown = true,
    queue = null,
    retryMilliseconds,
    initialValue,
    onLoaded,
    onError,
  }: AccumulatedResourceOptions<Loaded, Value>,
): Value | null {
  const [entry, setEntry] = useState<LoadedEntry<Value> | null>(() =>
    key === null || initialValue === undefined
      ? null
      : { key, value: initialValue },
  );
  if (key === null && entry !== null) setEntry(null);
  // Read by loads that start before the last loaded value is rendered.
  const latest = useRef<Value | null>(entry?.value ?? null);
  const startLoading = useEffectEvent(() => load(latest.current));
  const delayOf = useEffectEvent(() =>
    typeof debounceMilliseconds === "function"
      ? debounceMilliseconds(latest.current)
      : debounceMilliseconds,
  );
  const settle = useEffectEvent((loadedKey: string, loaded: Loaded) => {
    const value = accumulate(loaded, latest.current);
    latest.current = value;
    setEntry({ key: loadedKey, value });
    onLoaded?.(value);
  });
  const fail = useEffectEvent((error: unknown) => onError?.(error));
  const queueOf = useEffectEvent(() => queue);
  const retryDelayOf = useEffectEvent(() => retryMilliseconds);
  const running = useRef<QueuedLoad | null>(null);
  const waiting = useRef<(() => void) | null>(null);
  const startedCount = useRef(0);
  const settledSerial = useRef(0);

  useEffect(() => {
    const started = startedCount;
    const settled = settledSerial;
    return () => {
      settled.current = started.current;
    };
  }, []);

  useEffect(() => {
    if (key === null) {
      settledSerial.current = startedCount.current;
      latest.current = null;
      return;
    }
    let isCurrent = true;
    let timer: number | undefined;
    let isLossReported = false;
    const loadQueue = queueOf();
    const start = () => {
      if (loadQueue !== null && running.current?.queue === loadQueue) {
        waiting.current = start;
        return;
      }
      startedCount.current += 1;
      const serial = startedCount.current;
      if (loadQueue !== null) running.current = { queue: loadQueue, serial };
      startLoading()
        .then((loaded) => {
          if (serial <= settledSerial.current) return;
          settledSerial.current = serial;
          settle(key, loaded);
        })
        .catch((error: unknown) => {
          if (!isCurrent) return;
          const isLost = error instanceof ConnectionLostError;
          if (!isLost || !isLossReported) fail(error);
          isLossReported = isLost;
          const retryDelay = retryDelayOf() ?? (isLost ? CONNECTION_RETRY_MILLISECONDS : undefined);
          if (retryDelay !== undefined) timer = window.setTimeout(start, retryDelay);
        })
        .finally(() => {
          if (running.current?.serial !== serial) return;
          running.current = null;
          const next = waiting.current;
          waiting.current = null;
          next?.();
        });
    };
    const delay = delayOf();
    if (delay > 0) timer = window.setTimeout(start, delay);
    else start();
    return () => {
      isCurrent = false;
      window.clearTimeout(timer);
      if (waiting.current === start) waiting.current = null;
    };
  }, [key]);

  if (key === null || entry === null) return null;
  return isStaleShown || entry.key === key ? entry.value : null;
}

/**
 * Loads a value whenever the key changes, never replacing a later answer with an earlier one. A null key clears the
 * value without loading; otherwise the last value stays shown while the next one loads unless isStaleShown is false.
 */
export function useAsyncResource<Value>(
  key: string | null,
  load: () => Promise<Value>,
  options: AsyncResourceOptions<Value> = {},
): Value | null {
  return useAccumulatedResource<Value, Value>(key, load, {
    ...options,
    accumulate: keepLoaded,
  });
}
