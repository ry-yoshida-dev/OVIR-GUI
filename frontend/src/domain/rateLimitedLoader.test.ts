import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RateLimitedLoader } from "./rateLimitedLoader";

function setUp(load = vi.fn(() => Promise.resolve("value"))) {
  const onLoaded = vi.fn();
  const onFailed = vi.fn();
  return { load, onLoaded, onFailed, loader: new RateLimitedLoader({ load, onLoaded, onFailed }) };
}

describe("RateLimitedLoader", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("loads the changes of a short job at once", async () => {
    const { loader, load, onLoaded } = setUp();
    for (let change = 0; change < 3; change += 1) {
      loader.request();
      await vi.advanceTimersByTimeAsync(100);
    }
    expect(load).toHaveBeenCalledTimes(3);
    expect(onLoaded).toHaveBeenCalledTimes(3);
  });

  it("loads about once a second while changes keep coming, and once more after the last", async () => {
    const { loader, load } = setUp();
    for (let change = 0; change < 200; change += 1) {
      loader.request();
      await vi.advanceTimersByTimeAsync(50);
    }
    expect(load.mock.calls.length).toBeLessThanOrEqual(16);
    expect(load.mock.calls.length).toBeGreaterThanOrEqual(12);
    const countBefore = load.mock.calls.length;
    await vi.advanceTimersByTimeAsync(1000);
    expect(load).toHaveBeenCalledTimes(countBefore + 1);
    await vi.advanceTimersByTimeAsync(10_000);
    expect(load).toHaveBeenCalledTimes(countBefore + 1);
  });

  it("loads an expedited change without waiting", async () => {
    const { loader, load } = setUp();
    for (let change = 0; change < 8; change += 1) {
      loader.request();
      await vi.advanceTimersByTimeAsync(10);
    }
    const countBefore = load.mock.calls.length;
    loader.expedite();
    await vi.advanceTimersByTimeAsync(0);
    expect(load).toHaveBeenCalledTimes(countBefore + 1);
    loader.expedite();
    loader.request();
    await vi.advanceTimersByTimeAsync(0);
    expect(load).toHaveBeenCalledTimes(countBefore + 2);
  });

  it("loads again when asked during a load", async () => {
    let finish: (value: string) => void = () => undefined;
    const { loader, load } = setUp(vi.fn(() => new Promise<string>((resolve) => (finish = resolve))));
    loader.request();
    loader.request();
    loader.request();
    expect(load).toHaveBeenCalledTimes(1);
    finish("first");
    await vi.advanceTimersByTimeAsync(0);
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("retries a failed load until it succeeds", async () => {
    const load = vi.fn(() => Promise.resolve("value"));
    load.mockRejectedValueOnce(new Error("busy"));
    const { loader, onLoaded, onFailed } = setUp(load);
    loader.request();
    await vi.advanceTimersByTimeAsync(0);
    expect(onFailed).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(2000);
    expect(onLoaded).toHaveBeenCalledWith("value");
    await vi.advanceTimersByTimeAsync(10_000);
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("stays quiet once disposed", async () => {
    const load = vi.fn(() => Promise.reject(new Error("gone")));
    const { loader, onFailed } = setUp(load);
    loader.request();
    loader.dispose();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(load).toHaveBeenCalledTimes(1);
    expect(onFailed).not.toHaveBeenCalled();
  });
});
