import { useCallback, useLayoutEffect, useRef } from "react";

/**
 * Keeps one function for the life of the component that calls the latest callback, so that memoised children given it
 * do not render again when the callback changes. For event handlers only, not for use while rendering.
 */
export function useStableCallback<Arguments extends unknown[], Result>(
  callback: (...values: Arguments) => Result,
): (...values: Arguments) => Result {
  const latest = useRef(callback);
  useLayoutEffect(() => {
    latest.current = callback;
  }, [callback]);
  return useCallback((...values: Arguments) => latest.current(...values), []);
}
