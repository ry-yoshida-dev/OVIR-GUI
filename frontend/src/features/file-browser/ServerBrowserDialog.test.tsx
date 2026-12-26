import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import type { DirectoryListing } from "@/api/types";
import { ServerBrowserDialog } from "./ServerBrowserDialog";

/** Answers waiting to be sent, by the folder asked for. */
let answers: Map<string | undefined, (listing: DirectoryListing) => void>;

function listingOf(path: string): DirectoryListing {
  return { path, parent: "/", directories: [], files: [], shortcuts: [], unnameable_count: 0 };
}

async function answer(path: string | undefined, listing: DirectoryListing): Promise<void> {
  await act(async () => answers.get(path)?.(listing));
}

beforeEach(() => {
  window.localStorage.clear();
  answers = new Map();
  vi.spyOn(api, "files").mockImplementation((path) => new Promise((resolve) => answers.set(path, resolve)));
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe("ServerBrowserDialog", () => {
  it("does not take the late answer for another folder as the folder chosen", async () => {
    const onChoose = vi.fn<(paths: readonly string[]) => void>();
    render(<ServerBrowserDialog mode="directory" title="Choose" onChoose={onChoose} onClose={vi.fn()} />);
    await answer(undefined, listingOf("/home"));
    const field = screen.getByLabelText<HTMLInputElement>("Path on the server");
    fireEvent.change(field, { target: { value: "/slow" } });
    fireEvent.click(screen.getByText("Go"));
    fireEvent.change(field, { target: { value: "/wanted" } });
    fireEvent.click(screen.getByText("Choose This Folder"));
    await answer("/slow", listingOf("/slow"));
    expect(onChoose).not.toHaveBeenCalled();
    expect(field.value).toBe("/wanted");
    await answer("/wanted", listingOf("/wanted"));
    expect(onChoose).toHaveBeenCalledExactlyOnceWith(["/wanted"]);
  });
});
