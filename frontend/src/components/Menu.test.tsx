import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { type MenuEntry, useMenu } from "./Menu";

afterEach(cleanup);

function Opener({ completed }: { readonly completed: Promise<readonly MenuEntry[]> }): ReactNode {
  const menu = useMenu();
  return (
    <>
      <button onClick={(event) => menu.openBelow(event.currentTarget, [{ label: "Looking…", isDisabled: true }], completed)}>
        Open
      </button>
      {menu.element}
    </>
  );
}

describe("useMenu", () => {
  it("opens at once and completes the entries while it is open", async () => {
    let complete: (entries: readonly MenuEntry[]) => void = () => undefined;
    render(<Opener completed={new Promise((resolve) => (complete = resolve))} />);
    fireEvent.click(screen.getByText("Open"));
    expect(screen.getByRole("menuitem").textContent).toContain("Looking…");
    await act(async () => complete([{ label: "Delete" }]));
    expect(screen.getByRole("menuitem").textContent).toContain("Delete");
  });

  it("stays closed when the entries are complete only after it was closed", async () => {
    let complete: (entries: readonly MenuEntry[]) => void = () => undefined;
    render(<Opener completed={new Promise((resolve) => (complete = resolve))} />);
    fireEvent.click(screen.getByText("Open"));
    fireEvent.keyDown(screen.getByRole("menu"), { key: "Tab" });
    await act(async () => complete([{ label: "Delete" }]));
    expect(screen.queryByRole("menu")).toBeNull();
  });
});
