import { useCallback, useMemo } from "react";
import type { TaskValue } from "@/api/types";
import {
  DEFAULT_DISPLAY_OPTIONS,
  type DisplayOptions,
} from "@/domain/displayOptions";
import { useStoredState } from "@/behaviors/useStoredState";
import { type FieldGuards, isBoolean, isNumber, objectOf, oneOf, optional } from "@/domain/guards";

type DisplayOptionsByTask = Partial<Record<TaskValue, Partial<DisplayOptions>>>;

const NO_STORED_OPTIONS: DisplayOptionsByTask = {};

const areStoredOptions = optional(
  objectOf<Partial<DisplayOptions>>({
    isLabelShown: optional(isBoolean),
    isConfidenceShown: optional(isBoolean),
    isRejectedShown: optional(isBoolean),
    isComparedShown: optional(isBoolean),
    lineWidth: optional(isNumber),
    isFilled: optional(isBoolean),
    isMaskShown: optional(isBoolean),
    isMaskBoxShown: optional(isBoolean),
    maskOpacity: optional(isNumber),
    isScorePanelShown: optional(isBoolean),
    isInterpolated: optional(isBoolean),
    belowMinimum: optional(oneOf("dim", "hide")),
  }),
);
const STORED_FIELDS: FieldGuards<DisplayOptionsByTask> = {
  classification: areStoredOptions,
  detection: areStoredOptions,
  segmentation: areStoredOptions,
};

export function useTaskDisplayOptions(
  task: TaskValue,
): [DisplayOptions, (display: DisplayOptions) => void] {
  const [stored, setStored] = useStoredState<DisplayOptionsByTask>(
    "ovir-gui.display-by-task",
    NO_STORED_OPTIONS,
    STORED_FIELDS,
  );
  const display = useMemo(
    () => ({ ...DEFAULT_DISPLAY_OPTIONS, ...stored[task] }),
    [stored, task],
  );
  const setDisplay = useCallback(
    (next: DisplayOptions) =>
      setStored((current) => ({ ...current, [task]: next })),
    [setStored, task],
  );
  return [display, setDisplay];
}
