import { describe, expect, it } from "vitest";
import { galleryGridHeightOf, galleryLayoutOf, galleryRowCountOf } from "@/domain/galleryLayout";

describe("galleryLayoutOf", () => {
  it.each([
    [0, 1],
    [345, 1],
    [346, 2],
    [1000, 5],
  ])("fits a grid %d wide with %d columns", (width, columnCount) => {
    expect(galleryLayoutOf(width).columnCount).toBe(columnCount);
  });

  it("stretches the tiles over the width", () => {
    const layout = galleryLayoutOf(410);
    expect(layout).toEqual({ columnCount: 2, tileHeight: 150, rowPitch: 160 });
    expect(galleryRowCountOf(5, layout)).toBe(3);
    expect(galleryGridHeightOf(3, layout)).toBe(470);
    expect(galleryGridHeightOf(0, layout)).toBe(0);
  });
});
