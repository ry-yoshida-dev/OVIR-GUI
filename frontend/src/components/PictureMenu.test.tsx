import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PictureMenu, type PictureOption } from "./PictureMenu";

const OPTIONS: readonly PictureOption<string>[] = [
  { value: "first", title: "First", isAvailable: true },
  { value: "second", title: "Second", isAvailable: false },
  { value: "third", title: "Third", isAvailable: true },
];

afterEach(cleanup);

describe("PictureMenu", () => {
  it("tells assistive technology which option the arrow keys reached", () => {
    render(
      <PictureMenu
        anchor={document.body}
        label="Mode"
        options={OPTIONS}
        isChosen={(option) => option.value === "first"}
        isMultiple={false}
        description={undefined}
        preview={undefined}
        columns={[]}
        unavailableTitle={undefined}
        onChoose={vi.fn()}
        onClose={vi.fn()}
      />,
    );
    const list = screen.getByRole("listbox", { name: "Mode" });
    const announced = () => document.getElementById(list.getAttribute("aria-activedescendant") ?? "")?.textContent;
    expect(announced()).toContain("First");
    fireEvent.keyDown(list, { key: "ArrowDown" });
    expect(announced()).toContain("Third");
  });
});
