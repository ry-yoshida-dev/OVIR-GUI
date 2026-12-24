import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { StatusMessage } from "@/api/types";
import { PASSING_MESSAGE_MILLISECONDS, useAppMessages } from "@/state/useAppMessages";

const RESTORED: StatusMessage = { message: "Restored 2 files.", serial: 1, is_warning: false };
const OUT_OF_MEMORY: StatusMessage = { message: "GPU memory ran out.", serial: 2, is_warning: true };

interface Received {
  readonly status: StatusMessage | null;
  readonly warning: StatusMessage | null;
}

function shownMessages(first: Received, dismiss: (serial: number) => void = () => undefined) {
  return renderHook(({ status, warning }: Received) => useAppMessages(status, warning, dismiss), { initialProps: first });
}

describe("useAppMessages", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("shows a status for a while only", () => {
    const { result, rerender } = shownMessages({ status: RESTORED, warning: null });
    expect(result.current.passing).toBe(RESTORED.message);
    act(() => vi.advanceTimersByTime(PASSING_MESSAGE_MILLISECONDS));
    expect(result.current.passing).toBeNull();
    rerender({ status: { ...RESTORED }, warning: null });
    expect(result.current.passing).toBeNull();
    rerender({ status: { ...RESTORED, serial: 2 }, warning: null });
    expect(result.current.passing).toBe(RESTORED.message);
  });

  it("gives a later message its full time", () => {
    const { result } = shownMessages({ status: RESTORED, warning: null });
    act(() => vi.advanceTimersByTime(PASSING_MESSAGE_MILLISECONDS - 1));
    act(() => result.current.report("Saved."));
    act(() => vi.advanceTimersByTime(PASSING_MESSAGE_MILLISECONDS - 1));
    expect(result.current.passing).toBe("Saved.");
  });

  it("keeps a warning past later messages and dismisses it by its number", () => {
    const dismiss = vi.fn();
    const { result, rerender } = shownMessages({ status: OUT_OF_MEMORY, warning: OUT_OF_MEMORY }, dismiss);
    expect(result.current.passing).toBeNull();
    rerender({ status: { ...RESTORED, serial: 3 }, warning: OUT_OF_MEMORY });
    act(() => vi.advanceTimersByTime(PASSING_MESSAGE_MILLISECONDS));
    expect(result.current.warning).toBe(OUT_OF_MEMORY.message);
    act(() => result.current.dismissWarning());
    expect(dismiss).toHaveBeenCalledWith(OUT_OF_MEMORY.serial);
  });

  it("dismisses a warning of the browser before the one of the server", () => {
    const dismiss = vi.fn();
    const { result } = shownMessages({ status: OUT_OF_MEMORY, warning: OUT_OF_MEMORY }, dismiss);
    act(() => result.current.warn("Cannot play."));
    expect(result.current.warning).toBe("Cannot play.");
    act(() => result.current.dismissWarning());
    expect(result.current.warning).toBe(OUT_OF_MEMORY.message);
    expect(dismiss).not.toHaveBeenCalled();
  });
});
