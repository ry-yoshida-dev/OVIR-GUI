import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import type { ClassEntry } from "@/api/types";
import { DialogHost } from "@/components/DialogHost";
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
  it("sends an image only when its turn is near, as the server keeps few, and asks before dropping them", async () => {
    const upload = vi
      .spyOn(api, "uploadReference")
      .mockImplementation((file) => Promise.resolve({ draft_id: file.name, name: file.name, width: 8, height: 8 }));
    const onClose = vi.fn();
    const { container } = render(
      <DialogHost>
        <ReferenceDialog classIndex={0} classEntry={CLASS} hasShownPicture={false} imageSuffixes={[".png"]} onClose={onClose} />
      </DialogHost>,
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

    fireEvent.keyDown(document.body, { key: "Escape" });
    expect(await screen.findByText("19 images are not added yet. Discard them?")).toBeDefined();
    fireEvent.click(screen.getByText("Discard"));
    await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
  });
});
