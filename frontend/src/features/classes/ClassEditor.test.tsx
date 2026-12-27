import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import type { ClassEntry } from "@/api/types";
import { DialogHost } from "@/components/DialogHost";
import { ClassEditor } from "./ClassEditor";

function classOf(name: string): ClassEntry {
  return { name, color: "#ff0000", phrases: [name], references: [], exemplar_count: 0, object_count: 0, drawings: [] };
}

function editorOf(names: readonly string[]) {
  const ignore = () => undefined;
  return (
    <DialogHost>
      <ClassEditor
        isUsed
        classes={names.map(classOf)}
        classSet={{ name: "", names: [], is_edited: false, is_unsaved: false, directory: "/sets" }}
        isImagePromptSupported={false}
        drawingKinds={[]}
        isPointSupported={false}
        unusedReasonOf={() => ""}
        labelMode={null}
        onLabelModeChange={ignore}
        onReport={ignore}
        onAddImagePrompt={ignore}
        onStartDrawing={ignore}
        onShowDrawing={ignore}
        onOpenLibrary={ignore}
        onEditAsText={ignore}
      />
    </DialogHost>
  );
}

const rowOf = (name: string) => screen.getByTitle(name);
const selectedText = () => document.querySelector('[role="treeitem"][aria-selected="true"]')?.textContent;

/** Adds a class after the selected one, answered by the server before the classes show it. */
async function addAfterSelection(name: string) {
  fireEvent.keyDown(screen.getByRole("tree"), { key: "Enter" });
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: { value: name } });
  await act(async () => void fireEvent.keyDown(input, { key: "Enter" }));
}

beforeEach(() => {
  // Elements have no size here, so a list this tall draws every row.
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(1000);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ClassEditor", () => {
  it("selects an added class once it is shown, and adds the next one after it", async () => {
    const add = vi.spyOn(api, "addClassRow").mockResolvedValue(undefined);
    const { rerender } = render(editorOf(["a", "b", "c"]));
    fireEvent.click(rowOf("a"));
    await addAfterSelection("new1");
    expect(selectedText()).not.toContain("b");
    await addAfterSelection("new2");
    expect(add.mock.calls).toEqual([
      ["new1", null, 1],
      ["new2", null, 2],
    ]);
    rerender(editorOf(["a", "new1", "b", "c"]));
    rerender(editorOf(["a", "new1", "new2", "b", "c"]));
    expect(selectedText()).toContain("new2");
  });

  it("keeps the name being typed when the class added before it shows", async () => {
    const add = vi.spyOn(api, "addClassRow").mockResolvedValue(undefined);
    const { rerender } = render(editorOf(["a", "b", "c"]));
    fireEvent.click(rowOf("a"));
    await addAfterSelection("new1");
    fireEvent.keyDown(screen.getByRole("tree"), { key: "Enter" });
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "new2" } });
    rerender(editorOf(["a", "new1", "b", "c"]));
    const input = screen.getByRole<HTMLInputElement>("textbox");
    expect(input.value).toBe("new2");
    expect(document.activeElement).toBe(input);
    await act(async () => void fireEvent.keyDown(input, { key: "Enter" }));
    expect(add).toHaveBeenLastCalledWith("new2", null, 2);
  });

  it("scrolls to a row when it is selected, not when the classes are shown anew", () => {
    const scroll = vi.spyOn(Element.prototype, "scrollIntoView").mockImplementation(() => undefined);
    const { rerender } = render(editorOf(["a", "b", "c"]));
    fireEvent.click(rowOf("a"));
    const count = scroll.mock.calls.length;
    expect(count).toBeGreaterThan(0);
    rerender(editorOf(["a", "b", "c"]));
    fireEvent.keyDown(screen.getByRole("tree"), { key: "ArrowRight" });
    expect(scroll.mock.calls.length).toBe(count);
  });

  it("tells how many classes there are and where each one is", () => {
    render(editorOf(["a", "b", "c"]));
    const row = rowOf("b").closest('[role="treeitem"]');
    expect(row?.getAttribute("aria-posinset")).toBe("2");
    expect(row?.getAttribute("aria-setsize")).toBe("3");
  });
});
