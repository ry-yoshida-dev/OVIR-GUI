import {
  arrayOf,
  type Guard,
  isBoolean,
  isNumber,
  isRecord,
  isString,
  nullable,
  objectOf,
  oneOf,
  optional,
  recordOf,
  tupleOf,
  variantOf,
} from "@/domain/guards";
import type * as Api from "./types";

const isNullableString = nullable(isString);
const isNullableNumber = nullable(isNumber);
const isUndoHistory = objectOf<Api.UndoHistory>({ undo: isNullableString, redo: isNullableString });
const isStrings = arrayOf(isString);
const isNumbers = arrayOf(isNumber);
const isBox = tupleOf<Api.Box>([isNumber, isNumber, isNumber, isNumber]);
const isPoint = tupleOf<[number, number]>([isNumber, isNumber]);

const isTask = oneOf<Api.TaskValue>("classification", "detection", "segmentation");
const isMediaKind = oneOf<Api.MediaKindValue>("image", "video");
const isPictureKey = objectOf<Api.PictureKey>({ path: isString, frame: isNullableNumber });

const isMediaEntry = objectOf<Api.MediaEntry>({
  path: isString,
  name: isString,
  kind: isMediaKind,
  state: oneOf("not_analyzed", "partial", "done", "outdated", "failed"),
  expected_count: isNumber,
  is_file_changed: isBoolean,
  recognized_count: isNumber,
  kept_count: isNumber,
  description: isString,
  frame_count: isNullableNumber,
  fps: isNullableNumber,
  is_frame_rate_constant: isBoolean,
  version: isNullableString,
  results_revision: isNullableString,
});

const isCurrentPicture = objectOf<Api.CurrentPicture>({
  path: isString,
  name: isString,
  kind: isMediaKind,
  frame: isNullableNumber,
  version: isNullableString,
  width: isNullableNumber,
  height: isNullableNumber,
  frame_count: isNullableNumber,
  fps: isNullableNumber,
  is_frame_rate_constant: isBoolean,
  playback: oneOf("none", "preparing", "ready", "failed"),
  playback_failure: nullable(isString),
  timestamp: isNullableString,
  is_sampled: isBoolean,
  error: isNullableString,
  is_brightness_adjusted: isBoolean,
});

const isPreset = objectOf<Api.PresetEntry>({
  name: isString,
  label: isString,
  licenses: isStrings,
  weights_path: isString,
  is_everything_supported: isBoolean,
  query_kinds: arrayOf(oneOf("text", "visual", "exemplar", "mark")),
  is_tracking_supported: isBoolean,
  benchmark: nullable(
    objectOf<Api.ModelBenchmark>({
      lvis_ap: isNullableNumber,
      lvis_split: nullable(oneOf("minival", "val")),
      is_lvis_zero_shot: isBoolean,
      gflops: isNullableNumber,
    }),
  ),
});

const isSegmentationTarget = oneOf<Api.SegmentationTargetValue>("all_matches", "single_match", "everything");

const isAggregationSteps = arrayOf(
  objectOf<Api.AggregationStep>({
    unit: oneOf("template", "prompt", "template_and_prompt"),
    timing: oneOf("embedding", "similarity"),
    method: oneOf("mean", "max", "median", "min", "logsumexp"),
  }),
);

const isModelSelection = objectOf<Api.ModelSelection>({
  backend: isString,
  preset_name: isString,
  device: isString,
  precision: isString,
  confidence_threshold: isNullableNumber,
  nms_iou_threshold: isNullableNumber,
  image_pooling: isNullableString,
  box_detector_label: isNullableString,
  tiling_grid_sizes: isNumbers,
  text_templates: nullable(isStrings),
  aggregation: nullable(isAggregationSteps),
  batch_size: isNullableNumber,
  picture_long_side_limit: isNullableNumber,
});

const isDrawingKind = oneOf<Api.DrawingKindValue>("exemplar", "mark");

const isModelState = objectOf<Api.ModelState>({
  families: arrayOf(objectOf<Api.FamilyEntry>({ value: isString, presets: arrayOf(isPreset) })),
  family: isString,
  usage: nullable(
    objectOf<Api.SegmentationUsage>({
      target: isSegmentationTarget,
      is_tracking: isBoolean,
      targets: arrayOf(objectOf({ value: isSegmentationTarget, title: isString, is_available: isBoolean })),
      is_tracking_available: isBoolean,
    }),
  ),
  prompt_mode: oneOf("classes", "marks", "automatic"),
  image_poolings: isStrings,
  is_box_prompted: isBoolean,
  drawing_kinds: arrayOf(objectOf<Api.DrawingKindEntry>({ value: isDrawingKind, is_used: isBoolean })),
  is_sequential: isBoolean,
  is_point_supported: isBoolean,
  tuning: objectOf<Api.ModelTuning>({
    confidence_label: isNullableString,
    is_nms_shown: isBoolean,
    is_minimum_confidence_shown: isBoolean,
  }),
  devices: arrayOf(objectOf<Api.DeviceEntry>({ value: isString, is_available: isBoolean })),
  precisions: arrayOf(objectOf<Api.PrecisionEntry>({ value: isString, label: isString, is_available: isBoolean })),
  idle_unload_minutes: isNullableNumber,
  idle_unload_choices: isNumbers,
  picture_long_side_range: isPoint,
  box_detectors: arrayOf(
    objectOf<Api.BoxDetectorEntry>({ label: isString, licenses: isStrings, weights_path: isString }),
  ),
  licenses: arrayOf(
    objectOf<Api.LicenseEntry>({
      value: isString,
      title: isString,
      license_name: isString,
      license_url: isString,
      notice: isString,
      install_command: isString,
      is_installed: isBoolean,
      is_accepted: isBoolean,
    }),
  ),
  selection: isModelSelection,
  is_image_prompt_supported: isBoolean,
  text_templates: nullable(isStrings),
  saved_templates: isStrings,
  aggregation: nullable(isAggregationSteps),
  default_aggregation: nullable(isAggregationSteps),
  aggregation_methods: arrayOf(
    objectOf({ value: oneOf("mean", "max", "median", "min", "logsumexp"), title: isString }),
  ),
  score_activation: nullable(oneOf("softmax", "sigmoid")),
  weights_path: isString,
  description: isString,
  benchmark_phrase_count: isNumber,
});

const isProfile = objectOf<Api.Profile>({
  key: isString,
  task: isTask,
  backend: isString,
  model_name: isString,
  weights_path: isString,
  device: isString,
  precision: isString,
  options: arrayOf(objectOf<Api.ProfileOption>({ name: isString, value: isString })),
  options_text: isString,
  file_count: isNumber,
  done_file_count: isNumber,
  expected_frame_count: isNumber,
  recognized_frame_count: isNumber,
  outdated_count: isNumber,
  finding_count: isNumber,
  median_inference_seconds: isNullableNumber,
});

const isStatusMessage = objectOf<Api.StatusMessage>({ message: isString, serial: isNumber, is_warning: isBoolean });

type ExemplarDrawing = Extract<Api.ClassDrawing, { kind: "exemplar" }>;
type MarkDrawing = Extract<Api.ClassDrawing, { kind: "mark" }>;

const isClassDrawing = variantOf<Api.ClassDrawing>("kind", {
  exemplar: objectOf<ExemplarDrawing>({
    kind: oneOf("exemplar"),
    path: isString,
    frame: isNullableNumber,
    label: isString,
    width: isNullableNumber,
    height: isNullableNumber,
    boxes: arrayOf(objectOf<Api.ClassExemplarBox>({ exemplar_id: isNumber, box: isBox, is_positive: isBoolean })),
  }),
  mark: objectOf<MarkDrawing>({
    kind: oneOf("mark"),
    path: isString,
    frame: isNullableNumber,
    label: isString,
    width: isNullableNumber,
    height: isNullableNumber,
    object_id: isNumber,
    positive_points: arrayOf(isPoint),
    negative_points: arrayOf(isPoint),
    box: nullable(isBox),
  }),
});

const isClassEntry = objectOf<Api.ClassEntry>({
  name: isString,
  color: isString,
  phrases: isStrings,
  references: arrayOf(
    objectOf<Api.ReferenceEntry>({
      name: isString,
      digest: isString,
      width: isNumber,
      height: isNumber,
      boxes: arrayOf(isBox),
    }),
  ),
  exemplar_count: isNumber,
  object_count: isNumber,
  drawings: arrayOf(isClassDrawing),
});

const isPicturePrompt = objectOf<Api.PicturePrompt>({
  path: isString,
  frame: isNullableNumber,
  exemplars: arrayOf(
    objectOf<Api.ExemplarEntry>({ exemplar_id: isNumber, index: isNumber, class_name: isString, box: isBox, is_positive: isBoolean }),
  ),
  marks: arrayOf(
    objectOf<Api.MarkEntry>({
      object_id: isNumber,
      class_name: isString,
      positive_points: arrayOf(isPoint),
      negative_points: arrayOf(isPoint),
      box: nullable(isBox),
    }),
  ),
  objects: arrayOf(
    objectOf<Api.MarkedObject>({ object_id: isNumber, class_name: isString, frames: arrayOf(isNullableNumber) }),
  ),
  next_object_id: isNumber,
  can_undo: isBoolean,
  can_redo: isBoolean,
});

const isProgress = objectOf<Api.Progress>({ title: isString, processed_count: isNumber, total_count: isNumber });
const isLabelMode = oneOf<Api.LabelModeValue>("single_label", "multi_label");
const isInferenceMode = oneOf<Api.InferenceModeValue>("shown", "all");

export const isWorkspaceState = objectOf<Api.StateUpdate>({
  media: arrayOf(isMediaEntry),
  media_revision: isString,
  media_since: isNullableString,
  current: nullable(isCurrentPicture),
  picture_prompt: nullable(isPicturePrompt),
  background_key: nullable(isPictureKey),
  task: objectOf<Api.TaskState>({ value: isTask, options: arrayOf(objectOf({ value: isTask, title: isString })) }),
  model: isModelState,
  profiles: arrayOf(isProfile),
  shown_profile_key: isNullableString,
  compared_profile_key: isNullableString,
  classes: arrayOf(isClassEntry),
  class_set: objectOf<Api.ClassSetState>({
    name: isString,
    is_edited: isBoolean,
    is_unsaved: isBoolean,
    names: isStrings,
    directory: isString,
  }),
  thresholds: objectOf<Api.Thresholds>({
    default_minimum: isNumber,
    class_minimums: recordOf(isNumber),
    prompt_minimums: recordOf(recordOf(isNumber)),
  }),
  suppression: objectOf<Api.DuplicateSuppression>({
    is_enabled: isBoolean,
    overlap_threshold: isNumber,
    class_overlap_thresholds: recordOf(isNumber),
  }),
  label_mode: nullable(
    objectOf<Api.LabelModeState>({
      value: isLabelMode,
      modes: arrayOf(objectOf({ value: isLabelMode, title: isString })),
    }),
  ),
  standard_minimum: isNumber,
  standard_overlap_threshold: isNumber,
  status: isStatusMessage,
  warning: nullable(isStatusMessage),
  activity: isString,
  export_progress: nullable(
    objectOf<Api.ExportActivity>({
      media: isMediaKind,
      title: isString,
      processed_count: isNullableNumber,
      total_count: isNullableNumber,
      is_cancelling: isBoolean,
    }),
  ),
  progress: nullable(isProgress),
  background_progress: nullable(isProgress),
  is_busy: isBoolean,
  class_history: isUndoHistory,
  media_history: isUndoHistory,
  acceptance_history: isUndoHistory,
  inference: objectOf<Api.InferenceState>({
    mode: isInferenceMode,
    is_auto: isBoolean,
    modes: arrayOf(objectOf({ value: isInferenceMode, label: isString })),
    pause_reason: isNullableString,
    is_following_playback: isBoolean,
    access_repository: isNullableString,
  }),
  sampling: objectOf({ frame_step: isNumber }),
  last_export: nullable(
    objectOf<Api.ExportSummary>({
      media: isMediaKind,
      format_name: isString,
      output_directory: isString,
      picture_count: isNumber,
      finding_count: isNumber,
      file_count: isNumber,
    }),
  ),
  upload_directory: isString,
  accepted_suffixes: isStrings,
  image_suffixes: isStrings,
});

const isFinding = objectOf<Api.Finding>({
  index: isNumber,
  class_name: isString,
  matched_prompt: isNullableString,
  matched_template: isNullableString,
  confidence: isNumber,
  box: nullable(isBox),
  area: isNullableNumber,
  similarity: optional(isNullableNumber),
  is_accepted: isBoolean,
  is_passing: isBoolean,
});

const isDrawnInstance = objectOf<Pick<Api.FrameInstance, "box" | "polygons" | "color">>({
  box: isBox,
  polygons: arrayOf(isNumbers),
  color: optional(isNullableString),
});

const isFrameInstance: Guard<Api.FrameInstance> = (value, trace): value is Api.FrameInstance =>
  isFinding(value, trace) && isDrawnInstance(value, trace);

const isFrameFinding: Guard<Api.Finding | Api.FrameInstance> = (
  value,
  trace,
): value is Api.Finding | Api.FrameInstance =>
  isRecord(value) && "polygons" in value ? isFrameInstance(value, trace) : isFinding(value, trace);

export const isFramePayload = objectOf<Api.FramePayload>({
  path: isString,
  frame: isNullableNumber,
  task: isTask,
  result_frame: isNullableNumber,
  is_recognized: isBoolean,
  is_exact: isBoolean,
  outdated: isNullableString,
  findings: arrayOf(isFrameFinding),
  scores: arrayOf(
    objectOf<Api.ClassScore>({
      class_name: isString,
      score: isNumber,
      logit: isNumber,
      similarity: isNullableNumber,
      matched_prompt: isNullableString,
      matched_template: isNullableString,
    }),
  ),
  compared: nullable(
    objectOf({ model_name: isString, findings: arrayOf(isFrameInstance), top_class: isNullableString }),
  ),
});

export const isVideoFrames = objectOf<Api.VideoFramesPayload>({
  path: isString,
  revision: isString,
  since: isNullableString,
  frames: arrayOf(isFramePayload),
});

export const isResults = objectOf<Api.ResultsUpdate>({
  profile_key: isNullableString,
  task: isTask,
  revision: isString,
  since: isNullableString,
  paths: nullable(arrayOf(isString)),
  pictures: arrayOf(
    objectOf<Api.ResultPicture>({
      path: isString,
      name: isString,
      frame: isNullableNumber,
      seconds: isNullableNumber,
      width: isNumber,
      height: isNumber,
      outdated: isNullableString,
      is_file_changed: isBoolean,
      scores: arrayOf(
        objectOf<Api.RankedScore>({ class_name: isString, score: isNumber, is_reaching_minimum: isBoolean }),
      ),
      findings: arrayOf(isFinding),
    }),
  ),
});

export const isTimeline = objectOf<Api.TimelinePayload>({
  path: isString,
  frame_count: isNumber,
  fps: isNumber,
  frame_step: isNumber,
  frames: isNumbers,
  top_classes: arrayOf(isNullableString),
  classes: arrayOf(objectOf({ name: isString, color: isString, values: isNumbers })),
});

export const isObjectDocument = objectOf<Api.ObjectDocument>({
  format: oneOf("ovir-gui-objects"),
  version: isNumber,
  model: isNullableString,
  coordinate_space: isString,
  pictures: arrayOf(
    objectOf({
      path: isString,
      frame: isNullableNumber,
      width: isNumber,
      height: isNumber,
      objects: arrayOf(
        objectOf<Api.DocumentObject>({
          index: isNumber,
          class_name: isString,
          matched_prompt: isNullableString,
          confidence: isNumber,
          box: isBox,
          area: isNumber,
          polygons: arrayOf(arrayOf(isPoint)),
        }),
      ),
    }),
  ),
});

const isConfidenceSummary = objectOf<Api.ConfidenceSummaryPayload>({
  count: isNumber,
  minimum: isNumber,
  lower_decile: isNumber,
  lower_quartile: isNumber,
  median: isNumber,
  upper_quartile: isNumber,
  upper_decile: isNumber,
  maximum: isNumber,
  mean: isNumber,
});

const isClassMatrix = objectOf<Api.ClassMatrixPayload>({ class_names: isStrings, counts: arrayOf(isNumbers) });

const isPictureStatistics = arrayOf(
  objectOf<Api.PictureStatisticsPayload>({
    path: isString,
    frame: isNullableNumber,
    label: isString,
    finding_count: isNumber,
    kept_count: isNumber,
    kept_class_names: isStrings,
    best_confidence: isNullableNumber,
    top_margin: isNullableNumber,
  }),
);

const isResultStatistics = objectOf<Api.ResultStatisticsPayload>({
  picture_count: isNumber,
  recognized_count: isNumber,
  finding_count: isNumber,
  kept_count: isNumber,
  rejected_count: isNumber,
  below_minimum_count: isNumber,
  empty_picture_count: isNumber,
  threshold_step_count: isNumber,
  overlap_threshold: isNumber,
  classes: arrayOf(
    objectOf<Api.ClassStatisticsPayload>({
      class_name: isString,
      picture_count: isNumber,
      finding_count: isNumber,
      rejected_count: isNumber,
      below_minimum_count: isNumber,
      kept_count: isNumber,
      peak_count: isNumber,
      confidences: nullable(isConfidenceSummary),
      kept_confidences: nullable(isConfidenceSummary),
      threshold_curve: objectOf<Api.ThresholdCurvePayload>({ finding_counts: isNumbers, picture_counts: isNumbers }),
    }),
  ),
  kept_count_distribution: isNumbers,
  picture_lists: objectOf<Api.PictureListsPayload>({
    most_kept: isPictureStatistics,
    empty: isPictureStatistics,
    ambiguous: isPictureStatistics,
  }),
  co_occurrence: isClassMatrix,
  overlaps: nullable(isClassMatrix),
  runner_ups: nullable(isClassMatrix),
  margins: nullable(objectOf<Api.HistogramPayload>({ bin_counts: isNumbers, bin_width: isNumber })),
});

const isProfileComparison = objectOf<Api.ProfileComparisonPayload>({
  picture_count: isNumber,
  iou_threshold: isNumber,
  disagreeing_picture_count: isNumber,
  classes: arrayOf(
    objectOf<Api.ClassComparisonPayload>({
      class_name: isString,
      shown_count: isNumber,
      compared_count: isNumber,
      matched_count: isNumber,
      shown_only_count: isNumber,
      compared_only_count: isNumber,
      agreement: isNullableNumber,
      mean_matched_overlap: isNullableNumber,
    }),
  ),
  pictures: arrayOf(
    objectOf<Api.PictureDisagreementPayload>({
      path: isString,
      frame: isNullableNumber,
      label: isString,
      shown_count: isNumber,
      compared_count: isNumber,
      matched_count: isNumber,
      shown_only_count: isNumber,
      compared_only_count: isNumber,
    }),
  ),
  confusion: nullable(isClassMatrix),
});

export const isStatistics = objectOf<Api.StatisticsPayload>({
  model: isNullableString,
  compared_model: isNullableString,
  is_pending_inferable: isBoolean,
  task: isTask,
  statistics: nullable(isResultStatistics),
  comparison: nullable(isProfileComparison),
});

export const isClosedUploads = objectOf<Api.ClosedUploadsPayload>({
  file_count: isNumber,
  size_bytes: isNumber,
  is_closing_undoable: isBoolean,
});

export const isFrameTimes = objectOf<Api.FrameTimesPayload>({ seconds: isNumbers });

export const isMissingFiles = objectOf<Api.MissingFilesPayload>({
  serial: isNumber,
  file_count: isNumber,
  size_bytes: isNumber,
  folders: isStrings,
  folder_count: isNumber,
});

export const isStoredWeights = objectOf<Api.StoredWeightsPayload>({
  stored: arrayOf(objectOf<Api.StoredWeights>({ weights_path: isString, size_bytes: isNumber, is_in_use: isBoolean })),
});

export const isWeightsAccess = objectOf<Api.WeightsAccessPayload>({
  access: oneOf("granted", "login_needed", "approval_needed", "unknown"),
  repository: isString,
  user_name: isNullableString,
  request: nullable(oneOf("not_sent", "pending", "declined", "unclear")),
  is_reviewed_by_hand: nullable(isBoolean),
});

export const isBrowserLogin = objectOf<Api.BrowserLoginPayload>({ user_code: isString, verification_url: isString });
export const isHubLogin = objectOf<Api.HubLoginPayload>({ user_name: isString });

export const isOpenReply = objectOf<Api.OpenReply>({ unopened_paths: isStrings });
export const isShowReply = objectOf<Api.ShowReply>({ is_following_playback: isBoolean });
export const isActionReply = objectOf<Api.ActionReply>({
  status: oneOf("done", "rejected", "needs_approval"),
  message: isString,
  skipped_class_names: isStrings,
});
export const isSetMarkReply = objectOf<{ object_id: number }>({ object_id: isNumber });

export const isClassSetList = objectOf<{ entries: Api.ClassSetListEntry[] }>({
  entries: arrayOf(
    objectOf<Api.ClassSetListEntry>({
      name: isString,
      saved_at: isString,
      is_readable: isBoolean,
      class_names: isStrings,
      description: isString,
    }),
  ),
});
export const isClassSetPreview = objectOf<Api.ClassSetPreview>({ name: isString, classes: arrayOf(isClassEntry) });

export const isReferenceDraft = objectOf<Api.ReferenceDraft>({
  draft_id: isString,
  name: isString,
  width: isNumber,
  height: isNumber,
});

export const isDirectoryListing = objectOf<Api.DirectoryListing>({
  path: isString,
  parent: isNullableString,
  directories: isStrings,
  files: arrayOf(objectOf({ name: isString, kind: isMediaKind })),
  unnameable_count: isNumber,
  shortcuts: arrayOf(objectOf({ name: isString, path: isString })),
});

export const isEmbeddingPolicy = objectOf<{ parent_origins: string[] }>({ parent_origins: isStrings });

export const isExportPurpose = oneOf<Api.ExportPurposeValue>("annotations", "crops", "class_folders");
export const isCropImageFormat = oneOf<Api.CropImageFormatValue>("jpeg", "png");

export const isExportPlan = objectOf<Api.ExportPlan>({
  model_name: isString,
  options_text: isString,
  task: isTask,
  media: isMediaKind,
  picture_count: isNumber,
  pending_count: isNumber,
  is_pending_inferable: isBoolean,
  issue: isString,
  formats: arrayOf(
    objectOf<Api.ExportFormat>({
      value: isString,
      label: isString,
      is_confidence_supported: isBoolean,
      purpose: isExportPurpose,
      group_label: isString,
    }),
  ),
  purposes: arrayOf(objectOf({ value: isExportPurpose, label: isString, description: isString })),
  crop_image_formats: arrayOf(objectOf({ value: isCropImageFormat, label: isString })),
  default_directory: isString,
});

export const isLabelPreview = objectOf<Api.LabelPreview>({
  file_name: isString,
  text: isString,
  is_shown_picture_only: isBoolean,
  is_truncated: isBoolean,
});

export const isFolderEntryCount = objectOf<{ entry_count: number }>({ entry_count: isNumber });

export const isServerEvent = variantOf<Api.ServerEvent>("type", {
  changed: objectOf<Extract<Api.ServerEvent, { type: "changed" }>>({
    type: oneOf("changed"),
    topics: arrayOf(oneOf<Api.WorkspaceTopic>("state", "results", "class_sets")),
  }),
  notice: objectOf<Extract<Api.ServerEvent, { type: "notice" }>>({
    type: oneOf("notice"),
    level: oneOf("info", "error"),
    title: isString,
    message: isString,
  }),
});
