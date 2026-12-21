import type { TaskValue } from "@/api/types";
import {
  BOX_FINDING_COLUMNS,
  type ColumnDefinition,
  MASK_FINDING_COLUMNS,
  SCORE_COLUMNS,
} from "./resultColumns";

/** How a task draws each finding on a picture; classification draws none. */
export type FindingShape = "box" | "mask" | null;

export interface TaskView {
  readonly task: TaskValue;
  readonly label: string;
  readonly resultTitle: string;
  readonly findingNoun: string;
  readonly findingShape: FindingShape;
  readonly isGalleryAvailable: boolean;
  readonly isScoreBased: boolean;
  readonly isEmbeddingTuningShown: boolean;
  readonly columns: readonly ColumnDefinition[];
  readonly emptyPictureText: string;
  readonly drawnShapeNoun: string;
}

const NOTHING_FOUND_TEXT = "Nothing found";

const TASK_VIEWS: Record<TaskValue, TaskView> = {
  classification: {
    task: "classification",
    label: "Classification",
    resultTitle: "Predictions",
    findingNoun: "predictions",
    findingShape: null,
    isGalleryAvailable: true,
    isScoreBased: true,
    isEmbeddingTuningShown: true,
    columns: SCORE_COLUMNS,
    emptyPictureText: "Low confidence",
    drawnShapeNoun: "boxes",
  },
  detection: {
    task: "detection",
    label: "Detection",
    resultTitle: "Detections",
    findingNoun: "boxes",
    findingShape: "box",
    isGalleryAvailable: true,
    isScoreBased: false,
    isEmbeddingTuningShown: false,
    columns: BOX_FINDING_COLUMNS,
    emptyPictureText: NOTHING_FOUND_TEXT,
    drawnShapeNoun: "boxes",
  },
  segmentation: {
    task: "segmentation",
    label: "Segmentation",
    resultTitle: "Instances",
    findingNoun: "instances",
    findingShape: "mask",
    isGalleryAvailable: true,
    isScoreBased: false,
    isEmbeddingTuningShown: false,
    columns: MASK_FINDING_COLUMNS,
    emptyPictureText: NOTHING_FOUND_TEXT,
    drawnShapeNoun: "instances",
  },
};

export const DEFAULT_TASK: TaskValue = "detection";

export const TASK_ORDER: TaskValue[] = [
  "classification",
  "detection",
  "segmentation",
];

export function taskViewOf(task: TaskValue): TaskView {
  return TASK_VIEWS[task];
}
