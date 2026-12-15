import { describe, expect, it, vi } from "vitest";
import type { Finding, FrameInstance, FramePayload } from "@/api/types";
import { MaskOutlineCache, type OutlinedPicture, outlineKeyOf } from "@/domain/maskOutlineCache";

function instance(index: number, polygons: readonly (readonly number[])[]): FrameInstance {
  return {
    index,
    class_name: "car",
    matched_prompt: null,
    matched_template: null,
    confidence: 0.9,
    box: [0, 0, 10, 10],
    area: null,
    is_accepted: true,
    is_passing: true,
    polygons,
  };
}

function framePayload(findings: readonly (Finding | FrameInstance)[]): FramePayload {
  return {
    path: "/pictures/a.png",
    frame: null,
    task: "segmentation",
    result_frame: null,
    is_recognized: true,
    is_exact: true,
    outdated: null,
    findings,
    scores: [],
    compared: null,
  };
}

function pictureOf(path: string, frame: number | null = null, findings: Finding[] = [instance(0, [])]): OutlinedPicture {
  return { path, frame, findings };
}

function loaderOf(findings: (Finding | FrameInstance)[] = []) {
  return vi.fn<(path: string, frame: number | null) => Promise<FramePayload>>().mockResolvedValue(framePayload(findings));
}

describe("outlineKeyOf", () => {
  it("stays the same while findings are only reviewed", () => {
    const reviewed = { ...instance(0, []), is_accepted: false, is_passing: false };
    expect(outlineKeyOf(pictureOf("/a.png", null, [reviewed]))).toBe(outlineKeyOf(pictureOf("/a.png")));
  });

  it("changes with another inference", () => {
    const newer = { ...instance(0, []), confidence: 0.8 };
    expect(outlineKeyOf(pictureOf("/a.png", null, [newer]))).not.toBe(outlineKeyOf(pictureOf("/a.png")));
  });
});

describe("MaskOutlineCache", () => {
  it("loads the outlines of each instance by its index", async () => {
    const label: Finding = { ...instance(2, []), box: null };
    const load = loaderOf([instance(0, [[1, 2, 3, 4]]), instance(1, []), label]);
    const outlines = await new MaskOutlineCache(load).outlinesOf(pictureOf("/videos/a.mp4", 12));
    expect(load).toHaveBeenCalledWith("/videos/a.mp4", 12);
    expect([...outlines.entries()]).toEqual([
      [0, [[1, 2, 3, 4]]],
      [1, []],
    ]);
  });

  it("shares one request for the same picture and result", async () => {
    const load = loaderOf();
    const cache = new MaskOutlineCache(load);
    const picture = pictureOf("/pictures/a.png");
    expect(cache.has(outlineKeyOf(picture))).toBe(false);
    const first = cache.outlinesOf(picture);
    expect(cache.outlinesOf(pictureOf("/pictures/a.png"))).toBe(first);
    expect(cache.has(outlineKeyOf(picture))).toBe(true);
    await first;
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("loads again for another frame or another result", async () => {
    const load = loaderOf();
    const cache = new MaskOutlineCache(load);
    await cache.outlinesOf(pictureOf("/videos/a.mp4", 1));
    await cache.outlinesOf(pictureOf("/videos/a.mp4", 2));
    await cache.outlinesOf(pictureOf("/videos/a.mp4", 1, [instance(0, []), instance(1, [])]));
    expect(load).toHaveBeenCalledTimes(3);
  });

  it("forgets a failed request so that the next call retries", async () => {
    const load = loaderOf([instance(0, [[1, 1]])]).mockRejectedValueOnce(new Error("offline"));
    const cache = new MaskOutlineCache(load);
    await expect(cache.outlinesOf(pictureOf("/pictures/a.png"))).rejects.toThrow("offline");
    const outlines = await cache.outlinesOf(pictureOf("/pictures/a.png"));
    expect(outlines.get(0)).toEqual([[1, 1]]);
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("forgets the picture asked for longest ago once 512 are held", async () => {
    const load = loaderOf();
    const cache = new MaskOutlineCache(load);
    for (let picture = 0; picture < 512; picture += 1) await cache.outlinesOf(pictureOf(`/${picture}.png`));
    await cache.outlinesOf(pictureOf("/0.png"));
    await cache.outlinesOf(pictureOf("/512.png"));
    expect(load).toHaveBeenCalledTimes(513);
    await cache.outlinesOf(pictureOf("/0.png"));
    expect(load).toHaveBeenCalledTimes(513);
    await cache.outlinesOf(pictureOf("/1.png"));
    expect(load).toHaveBeenCalledTimes(514);
  });
});
