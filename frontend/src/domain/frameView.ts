import type { Finding, FrameInstance, FramePayload } from "@/api/types";
import type { DisplayOptions } from "./displayOptions";

export const FALLBACK_CLASS_COLOR = "#0072b2";
export const SWATCH_FALLBACK_COLOR = "var(--border-strong)";

/** Colors by class name in the order of the class list, which a record would not keep for names that are numbers. */
export type ClassColors = ReadonlyMap<string, string>;

export function classColorsOf(classes: readonly { readonly name: string; readonly color: string }[]): ClassColors {
  return new Map(classes.map(({ name, color }) => [name, color]));
}

export function classColorOf(
  classColors: ClassColors,
  className: string,
  fallback: string = FALLBACK_CLASS_COLOR,
): string {
  return classColors.get(className) ?? fallback;
}

export function isInstance(
  finding: Finding | FrameInstance,
): finding is FrameInstance {
  return "polygons" in finding && finding.box !== null;
}

export function labelOf(
  finding: Finding,
  options: DisplayOptions,
  prefix = "",
): string | undefined {
  if (!options.isLabelShown) return undefined;
  const confidence = options.isConfidenceShown
    ? ` ${finding.confidence.toFixed(2)}`
    : "";
  return `${prefix}${finding.class_name}${confidence}`;
}

export function visibleInstancesOf(
  frame: FramePayload,
  listedIndices: Set<number> | null,
  options: DisplayOptions,
): FrameInstance[] {
  return frame.findings
    .filter(isInstance)
    .filter(
      (finding) =>
        (listedIndices === null || listedIndices.has(finding.index)) &&
        (finding.is_accepted || options.isRejectedShown) &&
        (finding.is_passing || options.belowMinimum === "dim"),
    );
}

export function comparedOf(
  frame: FramePayload,
  options: DisplayOptions,
): FramePayload["compared"] {
  return options.isComparedShown ? frame.compared : null;
}
