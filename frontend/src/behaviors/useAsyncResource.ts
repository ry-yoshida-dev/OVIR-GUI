import { useEffect, useEffectEvent, useRef, useState } from "react";

interface AsyncResourceOptions<Value> {
  debounceMilliseconds?: number | ((previous: Value | null) => number);
  isStaleShown?: boolean;
  initialValue?: Value;
  onLoaded?: (value: Value) => void;
  onError?: (error: unknown) => void;
}

interface AccumulatedResourceOptions<Loaded, Value>
  extends AsyncResourceOptions<Value> {
  accumulate: (loaded: Loaded, previous: Value | null) => Value;
}

interface LoadedEntry<Value> {
  key: string;
  value: Value;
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
  const previous = entry?.value ?? null;
  const startLoading = useEffectEvent(() => load(previous));
  const delayOf = useEffectEvent(() =>
    typeof debounceMilliseconds === "function"
      ? debounceMilliseconds(previous)
      : debounceMilliseconds,
  );
  const settle = useEffectEvent((loadedKey: string, loaded: Loaded) => {
    const value = accumulate(loaded, previous);
    setEntry({ key: loadedKey, value });
    onLoaded?.(value);
  });
  const fail = useEffectEvent((error: unknown) => onError?.(error));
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
      return;
    }
    let isCurrent = true;
    const start = () => {
      startedCount.current += 1;
      const serial = startedCount.current;
      startLoading()
        .then((loaded) => {
          if (serial <= settledSerial.current) return;
          settledSerial.current = serial;
          settle(key, loaded);
        })
        .catch((error: unknown) => {
          if (isCurrent) fail(error);
        });
    };
    const delay = delayOf();
    const timer = delay > 0 ? window.setTimeout(start, delay) : undefined;
    if (timer === undefined) start();
    return () => {
      isCurrent = false;
      window.clearTimeout(timer);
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
