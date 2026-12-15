import type { Thresholds } from "@/api/types";

/**
 * Minimum confidence of a class: its own one, or the one for every class.
 */
export function classMinimumOf(thresholds: Thresholds, className: string): number {
  return thresholds.class_minimums[className] ?? thresholds.default_minimum;
}
