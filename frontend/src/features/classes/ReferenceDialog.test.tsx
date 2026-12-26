import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import type { ClassEntry } from "@/api/types";
import { ReferenceDialog } from "./ReferenceDialog";

const CLASS: ClassEntry = {
  name: "car",
  color: "#ff0000",
  phrases: [],
  references: [],
  exemplar_count: 0,
  object_count: 0,
  drawings: [],
};
const IMAGE_COUNT = 20;

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ReferenceDialog", () => {
  it("sends an image only when its turn is near, as the server keeps few", async () => {
    const upload = vi
      .spyOn(api, "uploadReference")
      .mockImplementation((file) => Promise.resolve({ draft_id: file.name, name: file.name, width: 8, height: 8 }));
    const { container } = render(
      <ReferenceDialog classIndex={0} classEntry={CLASS} hasShownPicture={false} imageSuffixes={[".png"]} onClose={vi.fn()} />,
    );
    const input = (container.ownerDocument.querySelector<HTMLInputElement>('input[type="file"]'));
    if (input === null) throw new Error("no file field");
    const files = Array.from({ length: IMAGE_COUNT }, (_, index) => new File(["x"], `${index}.png`));
    await act(async () => {
      fireEvent.change(input, { target: { files } });
    });
    expect(upload).toHaveBeenCalledTimes(2);
    expect(screen.getByText(/19 more images waiting/)).toBeDefined();
    await act(async () => {
      fireEvent.click(screen.getByText("Skip"));
    });
    expect(upload).toHaveBeenCalledTimes(3);
    expect(screen.getByText(/18 more images waiting/)).toBeDefined();
  });
});
