import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ClassEntry } from "@/api/types";
import { DialogHost } from "@/components/DialogHost";
import { ClassTextDialog } from "./ClassTextDialog";

const CLASS: ClassEntry = {
  name: "car",
  color: "#ff0000",
  phrases: ["car"],
  references: [],
  exemplar_count: 0,
  object_count: 0,
  drawings: [],
};
const QUESTION = /not applied yet/;

function openDialog(): () => void {
  const onClose = vi.fn();
  render(
    <DialogHost>
      <ClassTextDialog classes={[CLASS]} onClose={onClose} />
    </DialogHost>,
  );
  return onClose;
}

function edit(): void {
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "car\nbus" } });
}

afterEach(cleanup);

describe("ClassTextDialog", () => {
  it("closes at once when nothing was edited", () => {
    const onClose = openDialog();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("keeps the edited text when closing is taken back, also by a second Escape", async () => {
    const onClose = openDialog();
    edit();
    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(await screen.findByText(QUESTION)).toBeDefined();
    fireEvent.keyDown(document.body, { key: "Escape" });
    await waitFor(() => expect(screen.queryByText(QUESTION)).toBeNull());
    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole<HTMLTextAreaElement>("textbox").value).toBe("car\nbus");
  });

  it("discards the edited text once confirmed", async () => {
    const onClose = openDialog();
    edit();
    fireEvent.click(screen.getByRole("button", { name: "Close" }));
    fireEvent.click(await screen.findByText("Discard"));
    await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
  });

  it("discards the edited text at once by Cancel", () => {
    const onClose = openDialog();
    edit();
    fireEvent.click(screen.getByText("Cancel"));
    expect(onClose).toHaveBeenCalledOnce();
  });
});
