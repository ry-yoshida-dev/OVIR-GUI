import type { ReactElement } from "react";
import type { ModelSelection, ModelState, TaskValue } from "@/api/types";
import { taskViewOf } from "@/domain/taskViews";
import { NumberField } from "@/components/NumberField";
import { PoolingPicker } from "@/features/inference/PoolingPicker";
import { TilingPicker } from "@/features/inference/TilingPicker";

interface InferenceSettingsProps {
  readonly model: ModelState;
  readonly task: TaskValue;
  /** Why the settings cannot be changed now; null while they can. */
  readonly disabledReason: string | null;
  readonly onChange: (update: Partial<ModelSelection>) => void;
  /** Chooses the minutes without inference before the model is unloaded; null keeps it loaded. */
  readonly onUnloadingChange: (idleMinutes: number | null) => void;
}

const NEVER_UNLOADED = "never";
/** Long side large pictures are first shrunk to when shrinking is turned on. */
const DEFAULT_PICTURE_LONG_SIDE = 2048;

function idleTimeTitle(minutes: number): string {
  return minutes % 60 === 0 ? `After ${minutes / 60} h idle` : `After ${minutes} min idle`;
}

export function InferenceSettings({
  model,
  task,
  disabledReason,
  onChange: change,
  onUnloadingChange,
}: InferenceSettingsProps): ReactElement {
  const isDisabled = disabledReason !== null;
  const selection = model.selection;
  const taskView = taskViewOf(task);
  const confidenceLabel = model.tuning.confidence_label;
  const batchSize = selection.batch_size;
  const pictureLongSide = selection.picture_long_side_limit;
  const [smallestLongSide, largestLongSide] = model.picture_long_side_range;
  return (
    <div className={`form-grid${isDisabled ? " waits-for-job" : ""}`} title={disabledReason ?? undefined}>
      <span>Device</span>
      <select value={selection.device} disabled={isDisabled} onChange={(event) => change({ device: event.target.value })}>
        {model.devices.map((entry) => (
          <option key={entry.value} value={entry.value} disabled={!entry.is_available}>
            {entry.value}
            {entry.is_available ? "" : " (unavailable)"}
          </option>
        ))}
      </select>
      <span>Precision</span>
      <select value={selection.precision} disabled={isDisabled} onChange={(event) => change({ precision: event.target.value })}>
        {model.precisions.map((entry) => (
          <option key={entry.value} value={entry.value} disabled={!entry.is_available}>
            {entry.label}
            {entry.is_available ? "" : " (unavailable)"}
          </option>
        ))}
      </select>
      {batchSize !== null && (
        <>
          <span>Batch size</span>
          <span
            className="stepper-field"
            title="Pictures inferred together; results appear once a whole batch is done, so 1 shows each result soonest on a slow machine, and too large a batch runs out of GPU memory"
          >
            <span className="stepper-value">{batchSize}</span>
            <span className="stepper-buttons">
              <button
                type="button"
                disabled={isDisabled}
                onClick={() => change({ batch_size: batchSize * 2 })}
                title="Double"
                aria-label="Double the batch size"
              >
                ▲
              </button>
              <button
                type="button"
                disabled={isDisabled || batchSize <= 1}
                onClick={() => change({ batch_size: batchSize / 2 })}
                title="Halve"
                aria-label="Halve the batch size"
              >
                ▼
              </button>
            </span>
          </span>
        </>
      )}
      <span>Picture size</span>
      <div className="row picture-size-field">
        <label title="Recognize large pictures shrunk, so that models enlarging every mask to the picture size do not run out of memory; boxes and masks are mapped back to the full picture">
          <input
            type="checkbox"
            checked={pictureLongSide !== null}
            disabled={isDisabled}
            onChange={(event) =>
              change({ picture_long_side_limit: event.target.checked ? DEFAULT_PICTURE_LONG_SIDE : null })
            }
          />
          Shrink to
        </label>
        <NumberField
          value={pictureLongSide ?? DEFAULT_PICTURE_LONG_SIDE}
          minimum={smallestLongSide}
          maximum={largestLongSide}
          step={1}
          isDisabled={isDisabled || pictureLongSide === null}
          onCommit={(value) => change({ picture_long_side_limit: Math.round(value) })}
          width={72}
          title={`Long side in pixels, from ${smallestLongSide} to ${largestLongSide}`}
        />
        <span>px</span>
      </div>
      <span className="picture-size-note">Long side. Smaller pictures stay as they are.</span>
      <span>Unload model</span>
      <select
        value={model.idle_unload_minutes === null ? NEVER_UNLOADED : String(model.idle_unload_minutes)}
        title="Unload the model from memory when no inference has run for this long, so that other programs can use the GPU; it loads again at the next inference"
        onChange={(event) =>
          onUnloadingChange(event.target.value === NEVER_UNLOADED ? null : Number(event.target.value))
        }
      >
        <option value={NEVER_UNLOADED}>Never</option>
        {model.idle_unload_choices.map((minutes) => (
          <option key={minutes} value={String(minutes)}>
            {idleTimeTitle(minutes)}
          </option>
        ))}
      </select>
      {taskView.isEmbeddingTuningShown && (
        <>
          <span>Pooling</span>
          <PoolingPicker
            poolings={model.image_poolings}
            chosen={selection.image_pooling ?? model.image_poolings[0] ?? ""}
            isDisabled={isDisabled}
            onChoose={(pooling) => change({ image_pooling: pooling })}
          />
          <span>Tiling</span>
          <TilingPicker
            gridSizes={selection.tiling_grid_sizes}
            isDisabled={isDisabled}
            onChange={(gridSizes) => change({ tiling_grid_sizes: gridSizes })}
          />
        </>
      )}
      {confidenceLabel !== null && (
        <>
          <span>{confidenceLabel}</span>
          <NumberField
            value={selection.confidence_threshold ?? 0}
            isDisabled={isDisabled}
            onCommit={(value) => change({ confidence_threshold: value })}
          />
        </>
      )}
      {model.tuning.is_nms_shown && (
        <>
          <span>NMS</span>
          <div className="row">
            <label>
              <input
                type="checkbox"
                checked={selection.nms_iou_threshold !== null}
                disabled={isDisabled}
                onChange={(event) => change({ nms_iou_threshold: event.target.checked ? 0.5 : null })}
              />
              IoU
            </label>
            <div className="grow nms-iou-field">
              <NumberField
                value={selection.nms_iou_threshold ?? 0.5}
                isDisabled={isDisabled || selection.nms_iou_threshold === null}
                onCommit={(value) => change({ nms_iou_threshold: value })}
                width={90}
              />
            </div>
          </div>
        </>
      )}
      {model.is_box_prompted && (
        <>
          <span>Boxes from</span>
          <select
            value={selection.box_detector_label ?? ""}
            disabled={isDisabled}
            title="Open-vocabulary detector finding the boxes the segmenter masks"
            onChange={(event) => change({ box_detector_label: event.target.value === "" ? null : event.target.value })}
          >
            <option value="">Preset detector</option>
            {model.box_detectors.map((entry) => (
              <option key={entry.label} value={entry.label}>
                {entry.label}
              </option>
            ))}
          </select>
        </>
      )}
    </div>
  );
}
