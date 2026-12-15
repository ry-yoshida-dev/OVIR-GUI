import { useEffect, useState } from "react";
import { type FieldGuards, isRecord } from "@/domain/guards";

/** The initial value with every stored field that still has the expected type. */
export function restoredFrom<T extends object>(
  stored: string | null,
  initial: T,
  fields: FieldGuards<T>,
): T {
  if (stored === null) return initial;
  let parsed: unknown;
  try {
    parsed = JSON.parse(stored);
  } catch {
    return initial;
  }
  if (!isRecord(parsed)) return initial;
  const restored: T = { ...initial };
  for (const key in fields) {
    const value = parsed[key];
    const guard = fields[key];
    if (key in parsed && guard(value)) restored[key] = value;
  }
  return restored;
}

/**
 * State kept in the browser across sessions. Stored fields that do not match their guard start from the initial value.
 */
export function useStoredState<T extends object>(
  key: string,
  initial: T,
  fields: FieldGuards<T>,
): [T, (value: T | ((current: T) => T)) => void] {
  const [value, setValue] = useState<T>(() => {
    try {
      return restoredFrom(window.localStorage.getItem(key), initial, fields);
    } catch {
      return initial;
    }
  });
  useEffect(() => {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* storage may be unavailable */
    }
  }, [key, value]);
  return [value, setValue];
}
