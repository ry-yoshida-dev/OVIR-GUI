import type { Finding, FramePayload } from "@/api/types";
import { isInstance } from "./frameView";

export type MaskOutlines = ReadonlyMap<number, readonly (readonly number[])[]>;

export interface OutlinedPicture {
  readonly path: string;
  readonly frame: number | null;
  readonly findings: readonly Finding[];
}

/**
 * Names the result of a picture by what inference found, so that it stays the same while thresholds and reviews only
 * mark or hide findings.
 */
export function outlineKeyOf({ path, frame, findings }: OutlinedPicture): string {
  return JSON.stringify([path, frame, findings.map(({ index, confidence, area }) => [index, confidence, area])]);
}

/**
 * Mask outlines of the pictures shown in a gallery, loaded once per picture and result; a picture listed under
 * several classes shares one request. The pictures asked for longest ago are forgotten first.
 */
export class MaskOutlineCache {
  private static readonly CAPACITY = 512;
  private readonly loaded = new Map<string, Promise<MaskOutlines>>();

  constructor(private readonly load: (path: string, frame: number | null) => Promise<FramePayload>) {}

  has(key: string): boolean {
    return this.loaded.has(key);
  }

  outlinesOf(picture: OutlinedPicture): Promise<MaskOutlines> {
    const key = outlineKeyOf(picture);
    const cached = this.loaded.get(key);
    if (cached !== undefined) {
      this.loaded.delete(key);
      this.loaded.set(key, cached);
      return cached;
    }
    const oldest = this.loaded.keys().next();
    if (this.loaded.size >= MaskOutlineCache.CAPACITY && oldest.done !== true) this.loaded.delete(oldest.value);
    const loading = this.load(picture.path, picture.frame).then(
      (payload): MaskOutlines =>
        new Map(payload.findings.filter(isInstance).map((finding) => [finding.index, finding.polygons] as const)),
    );
    loading.catch(() => this.loaded.delete(key));
    this.loaded.set(key, loading);
    return loading;
  }
}
