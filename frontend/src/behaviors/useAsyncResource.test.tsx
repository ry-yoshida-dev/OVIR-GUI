import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ConnectionLostError } from "@/domain/connectionLostError";
import { useAsyncResource } from "./useAsyncResource";

const load = vi.fn<() => Promise<string>>();
const onError = vi.fn<(error: unknown) => void>();

beforeEach(() => {
  vi.useFakeTimers();
  load.mockReset();
  onError.mockReset();
});

afterEach(() => {
  vi.useRealTimers();
});

async function pass(milliseconds: number): Promise<void> {
  await act(() => vi.advanceTimersByTimeAsync(milliseconds));
}

describe("useAsyncResource", () => {
  it("loads again after the connection was lost, reporting the loss once", async () => {
    load.mockRejectedValue(new ConnectionLostError());
    const { result } = renderHook(() => useAsyncResource("a", load, { onError }));
    await pass(7000);
    expect(load.mock.calls.length).toBeGreaterThan(2);
    expect(onError).toHaveBeenCalledTimes(1);
    load.mockResolvedValue("loaded");
    await pass(3000);
    expect(result.current).toBe("loaded");
    const count = load.mock.calls.length;
    await pass(5000);
    expect(load).toHaveBeenCalledTimes(count);
  });

  it("stops trying once the value is no longer wanted", async () => {
    load.mockRejectedValue(new ConnectionLostError());
    const { rerender } = renderHook(({ key }: { key: string | null }) => useAsyncResource(key, load, { onError }), {
      initialProps: { key: "a" as string | null },
    });
    await pass(0);
    rerender({ key: null });
    await pass(5000);
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("does not repeat a load the server refused", async () => {
    load.mockRejectedValue(new Error("No such file"));
    renderHook(() => useAsyncResource("a", load, { onError }));
    await pass(5000);
    expect(load).toHaveBeenCalledTimes(1);
    expect(onError).toHaveBeenCalledTimes(1);
  });
});
