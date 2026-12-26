import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { MediaEntry } from "@/api/types";
import { useMediaNavigation } from "./useMediaNavigation";

function image(path: string): MediaEntry {
  return {
    path,
    name: path.slice(1),
    kind: "image",
    state: "not_analyzed",
    expected_count: 1,
    is_file_changed: false,
    recognized_count: 0,
    kept_count: 0,
    description: "",
    frame_count: null,
    fps: null,
    is_frame_rate_constant: true,
    version: "1",
    results_revision: null,
  };
}

const MEDIA = ["/a.png", "/b.png", "/c.png", "/d.png"].map(image);

/** Steps through the media with a server that answers once told whether it showed the picture. */
function rendered() {
  const answers: ((isShown: boolean) => void)[] = [];
  const show = vi.fn<(path: string, frame: number | null) => Promise<boolean>>(
    () => new Promise((resolve) => answers.push(resolve)),
  );
  const clearSelection = vi.fn<() => void>();
  const hook = renderHook(({ currentPath }) => useMediaNavigation(MEDIA, currentPath, show, clearSelection), {
    initialProps: { currentPath: "/a.png" },
  });
  const step = (by: number) => act(() => hook.result.current.navigate(by));
  const answer = (isShown: boolean) => act(async () => answers.shift()?.(isShown));
  const shownPaths = () => show.mock.calls.map(([path]) => path);
  return { ...hook, step, answer, shownPaths };
}

describe("useMediaNavigation", () => {
  it("goes on from the file asked for last while the server is still showing another one", async () => {
    const { step, answer, shownPaths, rerender } = rendered();
    step(1);
    step(1);
    rerender({ currentPath: "/b.png" });
    step(1);
    step(1);
    expect(shownPaths()).toEqual(["/b.png", "/c.png", "/d.png"]);
    await answer(true);
    await answer(true);
    await answer(true);
    rerender({ currentPath: "/d.png" });
    step(-1);
    expect(shownPaths().at(-1)).toBe("/c.png");
  });

  it("starts from the shown file again after the server could not show the one asked for", async () => {
    const { step, answer, shownPaths } = rendered();
    step(2);
    await answer(false);
    step(1);
    expect(shownPaths()).toEqual(["/c.png", "/b.png"]);
  });

  it("starts from a file shown for another reason", async () => {
    const { step, answer, shownPaths, rerender } = rendered();
    step(1);
    rerender({ currentPath: "/b.png" });
    await answer(true);
    rerender({ currentPath: "/c.png" });
    step(1);
    expect(shownPaths()).toEqual(["/b.png", "/d.png"]);
  });

  it("goes on from the file asked for last when the answers arrive before the shown files", async () => {
    const { step, answer, shownPaths, rerender } = rendered();
    step(1);
    step(1);
    await answer(true);
    await answer(true);
    rerender({ currentPath: "/b.png" });
    step(1);
    expect(shownPaths()).toEqual(["/b.png", "/c.png", "/d.png"]);
  });
});
