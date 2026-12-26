import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import type { EmbedHandlers } from "@/domain/embedBridge";
import { useEmbedding } from "./useEmbedding";

let handlers: EmbedHandlers;

vi.mock("./useEmbedBridge", () => ({
  useEmbedBridge: (given: EmbedHandlers) => {
    handlers = given;
    return { isEmbedded: false, notify: () => undefined };
  },
}));

beforeEach(() => {
  renderHook(() => useEmbedding(null, null));
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("useEmbedding", () => {
  it("answers a request for a file that is not opened with an error", async () => {
    vi.spyOn(api, "openPaths").mockResolvedValue({ unopened_paths: ["/gone.png"] });
    const show = vi.spyOn(api, "show");
    await expect(handlers.open(["/gone.png"], null)).rejects.toThrow("Could not open /gone.png");
    expect(show).not.toHaveBeenCalled();
  });

  it("tells which of several files are not opened", async () => {
    vi.spyOn(api, "openPaths").mockResolvedValue({ unopened_paths: ["/gone.png"] });
    await expect(handlers.open(["/a.png", "/gone.png"], null)).resolves.toEqual({ unopened_paths: ["/gone.png"] });
  });

  it("opens a folder, which cannot be shown itself", async () => {
    vi.spyOn(api, "openPaths").mockResolvedValue({ unopened_paths: [] });
    vi.spyOn(api, "show").mockRejectedValue(new Error("not open"));
    await expect(handlers.open(["/folder"], null)).resolves.toEqual({ unopened_paths: [] });
  });
});
