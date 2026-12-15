import type { MarkEntry } from "@/api/types";

/**
 * What a mark is made of: how many points include and leave out, and whether it has a box.
 */
export function markContentText(mark: MarkEntry): string {
  const parts: string[] = [];
  if (mark.positive_points.length > 0) parts.push(`${mark.positive_points.length} +`);
  if (mark.negative_points.length > 0) parts.push(`${mark.negative_points.length} −`);
  if (mark.box !== null) parts.push("box");
  return parts.join(" · ");
}
