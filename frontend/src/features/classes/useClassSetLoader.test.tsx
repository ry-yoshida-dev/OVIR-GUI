import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import type { ClassEntry, ClassSetState } from "@/api/types";
import { DialogHost } from "@/components/DialogHost";
import { useClassSetLoader } from "./useClassSetLoader";

const SAVED: ClassSetState = { name: "road", is_edited: false, is_unsaved: false, names: ["road"], directory: "/sets" };
const DRAWN: ClassEntry = {
  name: "car",
  color: "#ff0000",
  phrases: ["car"],
  references: [],
  exemplar_count: 1,
  object_count: 0,
  drawings: [
    {
      kind: "exemplar",
      path: "/a.png",
      frame: null,
      label: "a.png",
      width: 4,
      height: 4,
      boxes: [{ exemplar_id: 1, box: [0, 0, 1, 1], is_positive: true }],
    },
  ],
};

function Loader(): ReactNode {
  const loader = useClassSetLoader(SAVED, [DRAWN], vi.fn());
  return (
    <>
      <button onClick={() => void loader.loadSet("same")}>Same</button>
      <button onClick={() => void loader.loadSet("other")}>Other</button>
      <button onClick={() => void loader.loadFile(new File([], "classes.txt"))}>File</button>
    </>
  );
}

async function press(text: string): Promise<void> {
  await act(async () => {
    fireEvent.click(screen.getByText(text));
  });
}

beforeEach(() => {
  const entry = { saved_at: "2026-12-26T00:00:00", is_readable: true, description: "" };
  vi.spyOn(api, "classSets").mockResolvedValue({
    entries: [
      { ...entry, name: "same", class_names: ["car", "dog"] },
      { ...entry, name: "other", class_names: ["dog"] },
    ],
  });
  vi.spyOn(api, "loadClassSet").mockResolvedValue();
  vi.spyOn(api, "loadClassFile").mockResolvedValue();
  render(
    <DialogHost>
      <Loader />
    </DialogHost>,
  );
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("useClassSetLoader", () => {
  it("loads a set holding every drawn class at once", async () => {
    await press("Same");
    expect(api.loadClassSet).toHaveBeenCalledWith("same");
  });

  it("asks before drawings are deleted", async () => {
    await press("Other");
    expect(api.loadClassSet).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog").textContent).toContain("1 drawing");
    await press("Discard and Load");
    expect(api.loadClassSet).toHaveBeenCalledWith("other");
  });

  it("asks before a file replaces drawn classes", async () => {
    await press("File");
    expect(api.loadClassFile).not.toHaveBeenCalled();
    await press("Cancel");
    expect(api.loadClassFile).not.toHaveBeenCalled();
  });
});
