export type Box = [number, number, number, number];

export type TaskValue = "classification" | "detection" | "segmentation";

export type MediaKindValue = "image" | "video";

export type PlaybackValue = "none" | "preparing" | "ready" | "failed";

export type MediaStateValue =
  "not_analyzed" | "partial" | "done" | "outdated" | "failed";

export interface PictureKey {
  readonly path: string;
  readonly frame: number | null;
}

export interface MediaEntry {
  readonly path: string;
  readonly name: string;
  readonly kind: MediaKindValue;
  readonly state: MediaStateValue;
  readonly expected_count: number;
  // Whether some results are from before the file was replaced.
  readonly is_file_changed: boolean;
  readonly recognized_count: number;
  readonly kept_count: number;
  readonly description: string;
  readonly frame_count: number | null;
  readonly fps: number | null;
  /** False when the frames of a video are shown at uneven times, which `FrameTimesPayload` tells. */
  readonly is_frame_rate_constant: boolean;
  // Changes whenever the file changes; null when the file cannot be inspected.
  readonly version: string | null;
  // Changes whenever the shown results of a video do; null for an image.
  readonly results_revision: string | null;
}

export interface CurrentPicture {
  readonly path: string;
  readonly name: string;
  readonly kind: MediaKindValue;
  readonly frame: number | null;
  readonly version: string | null;
  readonly width: number | null;
  readonly height: number | null;
  readonly frame_count: number | null;
  readonly fps: number | null;
  /** False when the frames of a video are shown at uneven times, which `FrameTimesPayload` tells. */
  readonly is_frame_rate_constant: boolean;
  readonly playback: PlaybackValue;
  /** Why the video could not be converted for the browser; null unless `playback` is "failed". */
  readonly playback_failure: string | null;
  readonly timestamp: string | null;
  readonly is_sampled: boolean;
  /** Why the file cannot be read; null when it can. */
  readonly error: string | null;
  /** Whether an image of more than 8 bits per pixel is shown and recognized scaled to 8. */
  readonly is_brightness_adjusted: boolean;
}

export type LvisSplitValue = "minival" | "val";

export interface ModelBenchmark {
  readonly lvis_ap: number | null;
  readonly lvis_split: LvisSplitValue | null;
  readonly is_lvis_zero_shot: boolean;
  readonly gflops: number | null;
}

export interface PresetEntry {
  readonly name: string;
  readonly label: string;
  readonly licenses: readonly string[];
  readonly weights_path: string;
  readonly is_everything_supported: boolean;
  readonly query_kinds: readonly QueryKindValue[];
  readonly is_tracking_supported: boolean;
  readonly benchmark: ModelBenchmark | null;
}

export interface StoredWeights {
  readonly weights_path: string;
  readonly size_bytes: number;
  readonly is_in_use: boolean;
}

export interface ClosedUploadsPayload {
  readonly file_count: number;
  readonly size_bytes: number;
  readonly is_closing_undoable: boolean;
}

/** Saved results of media files that no longer exist. */
export interface MissingFilesPayload {
  /** Names this search when the results it found are deleted. */
  readonly serial: number;
  readonly file_count: number;
  readonly size_bytes: number;
  /** The folders most of the files were in. */
  readonly folders: readonly string[];
  readonly folder_count: number;
}

export interface StoredWeightsPayload {
  readonly stored: readonly StoredWeights[];
}

export interface BoxDetectorEntry {
  readonly label: string;
  readonly licenses: readonly string[];
  readonly weights_path: string;
}

export type WeightsAccessValue =
  | "granted"
  | "login_needed"
  | "approval_needed"
  | "unknown";

/** Where the logged-in account's request for access stands; told only while approval is needed. */
export type AccessRequestValue = "not_sent" | "pending" | "declined" | "unclear";

export interface WeightsAccessPayload {
  readonly access: WeightsAccessValue;
  readonly repository: string;
  readonly user_name: string | null;
  readonly request: AccessRequestValue | null;
  readonly is_reviewed_by_hand: boolean | null;
}

export interface BrowserLoginPayload {
  readonly user_code: string;
  readonly verification_url: string;
}

export interface HubLoginPayload {
  readonly user_name: string;
}

export interface LicenseEntry {
  readonly value: string;
  readonly title: string;
  readonly license_name: string;
  readonly license_url: string;
  readonly notice: string;
  readonly install_command: string;
  readonly is_installed: boolean;
  readonly is_accepted: boolean;
}

export interface FamilyEntry {
  readonly value: string;
  readonly presets: readonly PresetEntry[];
}

export type SegmentationTargetValue = "all_matches" | "single_match" | "everything";

export interface SegmentationUsage {
  readonly target: SegmentationTargetValue;
  readonly is_tracking: boolean;
  readonly targets: readonly { readonly value: SegmentationTargetValue; readonly title: string; readonly is_available: boolean }[];
  readonly is_tracking_available: boolean;
}

export type PromptModeValue = "classes" | "marks" | "automatic";

export type QueryKindValue = "text" | "visual" | "exemplar" | "mark";

export type DrawingKindValue = "exemplar" | "mark";

export interface DrawingKindEntry {
  readonly value: DrawingKindValue;
  readonly is_used: boolean;
}

export interface ModelTuning {
  readonly confidence_label: string | null;
  readonly is_nms_shown: boolean;
  readonly is_minimum_confidence_shown: boolean;
}

export interface DeviceEntry {
  readonly value: string;
  readonly is_available: boolean;
}

export interface PrecisionEntry {
  readonly value: string;
  readonly label: string;
  readonly is_available: boolean;
}

export interface ModelSelection {
  readonly backend: string;
  readonly preset_name: string;
  readonly device: string;
  readonly precision: string;
  readonly confidence_threshold: number | null;
  readonly nms_iou_threshold: number | null;
  readonly image_pooling: string | null;
  readonly box_detector_label: string | null;
  readonly tiling_grid_sizes: readonly number[];
  readonly text_templates: readonly string[] | null;
  readonly aggregation: readonly AggregationStep[] | null;
  readonly batch_size: number | null;
  /** Pixels the long side of a recognized picture may have at most, larger ones being shrunk; null keeps full size. */
  readonly picture_long_side_limit: number | null;
}

export type AggregationUnitValue = "template" | "prompt" | "template_and_prompt";
export type AggregationTimingValue = "embedding" | "similarity";
export type AggregationMethodValue = "mean" | "max" | "median" | "min" | "logsumexp";
export type ScoreActivationValue = "softmax" | "sigmoid";

export interface AggregationStep {
  readonly unit: AggregationUnitValue;
  readonly timing: AggregationTimingValue;
  readonly method: AggregationMethodValue;
}

export interface TaskState {
  readonly value: TaskValue;
  readonly options: readonly { readonly value: TaskValue; readonly title: string }[];
}

export interface ModelState {
  readonly families: readonly FamilyEntry[];
  readonly family: string;
  readonly usage: SegmentationUsage | null;
  readonly prompt_mode: PromptModeValue;
  readonly image_poolings: readonly string[];
  readonly is_box_prompted: boolean;
  readonly drawing_kinds: readonly DrawingKindEntry[];
  readonly is_sequential: boolean;
  readonly is_point_supported: boolean;
  readonly tuning: ModelTuning;
  readonly devices: readonly DeviceEntry[];
  readonly precisions: readonly PrecisionEntry[];
  /** Minutes without inference before the model is unloaded; null while it stays loaded. */
  readonly idle_unload_minutes: number | null;
  readonly idle_unload_choices: readonly number[];
  /** Smallest and largest limit of the long side of a recognized picture. */
  readonly picture_long_side_range: readonly [number, number];
  readonly box_detectors: readonly BoxDetectorEntry[];
  readonly licenses: readonly LicenseEntry[];
  readonly selection: ModelSelection;
  readonly is_image_prompt_supported: boolean;
  readonly text_templates: readonly string[] | null;
  readonly saved_templates: readonly string[];
  readonly aggregation: readonly AggregationStep[] | null;
  readonly default_aggregation: readonly AggregationStep[] | null;
  readonly aggregation_methods: readonly { readonly value: AggregationMethodValue; readonly title: string }[];
  readonly score_activation: ScoreActivationValue | null;
  readonly weights_path: string;
  readonly description: string;
  readonly benchmark_phrase_count: number;
}

export interface ProfileOption {
  readonly name: string;
  readonly value: string;
}

export interface Profile {
  readonly key: string;
  readonly task: TaskValue;
  readonly backend: string;
  readonly model_name: string;
  readonly weights_path: string;
  readonly device: string;
  readonly precision: string;
  readonly options: readonly ProfileOption[];
  readonly options_text: string;
  readonly file_count: number;
  readonly done_file_count: number;
  readonly expected_frame_count: number;
  readonly recognized_frame_count: number;
  readonly outdated_count: number;
  readonly finding_count: number;
  /** Typical time the model spent on a picture; null when no stored result tells it. */
  readonly median_inference_seconds: number | null;
}

export interface ReferenceEntry {
  readonly name: string;
  readonly digest: string;
  readonly width: number;
  readonly height: number;
  readonly boxes: readonly Box[];
}

export interface ClassEntry {
  readonly name: string;
  readonly color: string;
  readonly phrases: readonly string[];
  readonly references: readonly ReferenceEntry[];
  readonly exemplar_count: number;
  readonly object_count: number;
  readonly drawings: readonly ClassDrawing[];
}

interface DrawnPicture {
  readonly path: string;
  readonly frame: number | null;
  readonly label: string;
  /** Size of the picture in pixels, null when its file cannot be read. */
  readonly width: number | null;
  readonly height: number | null;
}

export interface ClassExemplarBox {
  readonly exemplar_id: number;
  readonly box: Box;
  readonly is_positive: boolean;
}

export type ClassDrawing =
  | (DrawnPicture & { readonly kind: "exemplar"; readonly boxes: readonly ClassExemplarBox[] })
  | (DrawnPicture & Omit<MarkEntry, "class_name"> & { readonly kind: "mark" });

export interface ClassSetState {
  readonly name: string;
  readonly is_edited: boolean;
  readonly is_unsaved: boolean;
  readonly names: readonly string[];
  readonly directory: string;
}

export interface Thresholds {
  readonly default_minimum: number;
  readonly class_minimums: Record<string, number>;
  readonly prompt_minimums: Record<string, Record<string, number>>;
}

export type LabelModeValue = "single_label" | "multi_label";

export interface LabelModeState {
  readonly value: LabelModeValue;
  readonly modes: readonly { readonly value: LabelModeValue; readonly title: string }[];
}

export interface DuplicateSuppression {
  readonly is_enabled: boolean;
  readonly overlap_threshold: number;
  readonly class_overlap_thresholds: Record<string, number>;
}

export interface Progress {
  readonly title: string;
  readonly processed_count: number;
  readonly total_count: number;
}

/** Export being written, shown in place of the Export button of its media kind. */
export interface ExportActivity {
  readonly media: MediaKindValue;
  /** Stage, e.g. "Copying" or "Drawing frame". */
  readonly title: string;
  /** Pictures or frames of the stage done so far; null when the stage is not counted. */
  readonly processed_count: number | null;
  readonly total_count: number | null;
  readonly is_cancelling: boolean;
}

/** Numbered message of the server; a warning stays until the user dismisses it. */
export interface StatusMessage {
  readonly message: string;
  readonly serial: number;
  readonly is_warning: boolean;
}

export interface ExportSummary {
  readonly media: MediaKindValue;
  readonly format_name: string;
  readonly output_directory: string;
  readonly picture_count: number;
  readonly finding_count: number;
  readonly file_count: number;
}

export type InferenceModeValue = "shown" | "all";

export interface InferenceState {
  readonly mode: InferenceModeValue;
  readonly is_auto: boolean;
  readonly modes: readonly { readonly value: InferenceModeValue; readonly label: string }[];
  readonly pause_reason: string | null;
  readonly is_following_playback: boolean;
  readonly access_repository: string | null;
}

export interface ExemplarEntry {
  readonly exemplar_id: number;
  /** Position among the boxes of the picture, for the name shown; it changes as others are removed. */
  readonly index: number;
  readonly class_name: string;
  readonly box: Box;
  readonly is_positive: boolean;
}

export interface MarkEntry {
  readonly object_id: number;
  readonly class_name: string;
  readonly positive_points: readonly [number, number][];
  readonly negative_points: readonly [number, number][];
  readonly box: Box | null;
}

export interface MarkedObject {
  readonly object_id: number;
  readonly class_name: string;
  readonly frames: readonly (number | null)[];
}

export interface PicturePrompt {
  readonly path: string;
  readonly frame: number | null;
  readonly exemplars: readonly ExemplarEntry[];
  readonly marks: readonly MarkEntry[];
  readonly objects: readonly MarkedObject[];
  readonly next_object_id: number;
  readonly can_undo: boolean;
  readonly can_redo: boolean;
}

/**
 * State as the server sends it: with every open file, or only the files whose entry changed since the revision of the
 * media list the browser holds, in a list of the same files in the same order.
 */
export interface StateUpdate extends WorkspaceState {
  readonly media_revision: string;
  /** Revision the media follow; `null` when they are every open file. */
  readonly media_since: string | null;
}

export interface WorkspaceState {
  readonly media: readonly MediaEntry[];
  readonly current: CurrentPicture | null;
  readonly picture_prompt: PicturePrompt | null;
  readonly background_key: PictureKey | null;
  readonly task: TaskState;
  readonly model: ModelState;
  readonly profiles: readonly Profile[];
  readonly shown_profile_key: string | null;
  readonly compared_profile_key: string | null;
  readonly classes: readonly ClassEntry[];
  readonly class_set: ClassSetState;
  readonly thresholds: Thresholds;
  readonly suppression: DuplicateSuppression;
  readonly label_mode: LabelModeState | null;
  readonly standard_minimum: number;
  readonly standard_overlap_threshold: number;
  readonly status: StatusMessage;
  /** Latest warning the user has not dismissed. */
  readonly warning: StatusMessage | null;
  readonly activity: string;
  readonly export_progress: ExportActivity | null;
  readonly progress: Progress | null;
  readonly background_progress: Progress | null;
  readonly is_busy: boolean;
  /** What undoing and redoing would take back or apply again to the classes, e.g. "removing the class 'car'". */
  readonly class_history: UndoHistory;
  /** What undoing and redoing would take back or apply again to the open media, e.g. "closing 3 files". */
  readonly media_history: UndoHistory;
  /** What undoing and redoing would do to the findings kept and rejected in the shown results. */
  readonly acceptance_history: UndoHistory;
  readonly inference: InferenceState;
  readonly sampling: { readonly frame_step: number };
  readonly last_export: ExportSummary | null;
  readonly upload_directory: string;
  readonly accepted_suffixes: readonly string[];
  /** The image suffixes among `accepted_suffixes`, which example images may have. */
  readonly image_suffixes: readonly string[];
}

export interface UndoHistory {
  readonly undo: string | null;
  readonly redo: string | null;
}

export interface Finding {
  readonly index: number;
  readonly class_name: string;
  readonly matched_prompt: string | null;
  readonly matched_template: string | null;
  readonly confidence: number;
  readonly box: Box | null;
  readonly area: number | null;
  readonly similarity?: number | null;
  readonly is_accepted: boolean;
  readonly is_passing: boolean;
}

export interface FrameInstance extends Finding {
  readonly box: Box;
  readonly polygons: readonly (readonly number[])[];
  readonly color?: string | null;
}

export interface DocumentObject {
  readonly index: number;
  readonly class_name: string;
  readonly matched_prompt: string | null;
  readonly confidence: number;
  readonly box: Box;
  readonly area: number;
  readonly polygons: readonly (readonly [number, number][])[];
}

export interface ObjectDocument {
  readonly format: "ovir-gui-objects";
  readonly version: number;
  readonly model: string | null;
  readonly coordinate_space: string;
  readonly pictures: {
    readonly path: string;
    readonly frame: number | null;
    readonly width: number;
    readonly height: number;
    readonly objects: readonly DocumentObject[];
  }[];
}

export interface ClassScore {
  readonly class_name: string;
  readonly score: number;
  readonly logit: number;
  readonly similarity: number | null;
  readonly matched_prompt: string | null;
  readonly matched_template: string | null;
}

export interface RankedScore {
  readonly class_name: string;
  readonly score: number;
  readonly is_reaching_minimum: boolean;
}

export interface FramePayload {
  readonly path: string;
  readonly frame: number | null;
  readonly task: TaskValue;
  readonly result_frame: number | null;
  readonly is_recognized: boolean;
  readonly is_exact: boolean;
  readonly outdated: string | null;
  readonly findings: readonly (Finding | FrameInstance)[];
  readonly scores: readonly ClassScore[];
  readonly compared: {
    readonly model_name: string;
    readonly findings: readonly FrameInstance[];
    readonly top_class: string | null;
  } | null;
}

export interface VideoFramesPayload {
  readonly path: string;
  readonly revision: string;
  /** Revision of the results these frames change; null when they do not depend on frames held. */
  readonly since: string | null;
  readonly frames: readonly FramePayload[];
}

export interface ResultPicture {
  readonly path: string;
  readonly name: string;
  readonly frame: number | null;
  readonly seconds: number | null;
  readonly width: number;
  readonly height: number;
  readonly outdated: string | null;
  // Whether the file was replaced after it was inferred; exports leave such results out.
  readonly is_file_changed: boolean;
  readonly scores: readonly RankedScore[];
  readonly findings: readonly Finding[];
}

export interface ResultsPayload {
  readonly profile_key: string | null;
  readonly task: TaskValue;
  readonly pictures: readonly ResultPicture[];
}

/**
 * Result table as the server sends it: the whole table, or only the pictures that changed since the revision of the
 * table the browser holds.
 */
export interface ResultsUpdate extends ResultsPayload {
  readonly revision: string;
  /** Revision the changed pictures follow; `null` when the pictures are the whole table. */
  readonly since: string | null;
  /** Open files in list order, which orders the pictures; `null` with only the changed pictures. */
  readonly paths: readonly string[] | null;
}

/** Times of the frames of a video whose frame rate varies. */
export interface FrameTimesPayload {
  /** Seconds from the first frame, one per frame. */
  readonly seconds: readonly number[];
}

export interface TimelinePayload {
  readonly path: string;
  readonly frame_count: number;
  readonly fps: number;
  readonly frame_step: number;
  readonly frames: readonly number[];
  readonly top_classes: readonly (string | null)[];
  readonly classes: readonly { readonly name: string; readonly color: string; readonly values: readonly number[] }[];
}

export type ActionStatus = "done" | "rejected" | "needs_approval";

export interface OpenReply {
  /** Given files that are not open, such as missing or unsupported ones. */
  readonly unopened_paths: readonly string[];
}

export interface ShowReply {
  readonly is_following_playback: boolean;
}

export interface ActionReply {
  readonly status: ActionStatus;
  readonly message: string;
  readonly skipped_class_names: readonly string[];
}

export interface HistogramPayload {
  readonly bin_counts: readonly number[];
  readonly bin_width: number;
}

export interface ConfidenceSummaryPayload {
  readonly count: number;
  readonly minimum: number;
  readonly lower_decile: number;
  readonly lower_quartile: number;
  readonly median: number;
  readonly upper_quartile: number;
  readonly upper_decile: number;
  readonly maximum: number;
  readonly mean: number;
}

export interface ThresholdCurvePayload {
  readonly finding_counts: readonly number[];
  readonly picture_counts: readonly number[];
}

export interface ClassStatisticsPayload {
  readonly class_name: string;
  readonly picture_count: number;
  readonly finding_count: number;
  readonly rejected_count: number;
  readonly below_minimum_count: number;
  readonly kept_count: number;
  readonly peak_count: number;
  readonly confidences: ConfidenceSummaryPayload | null;
  readonly kept_confidences: ConfidenceSummaryPayload | null;
  readonly threshold_curve: ThresholdCurvePayload;
}

export interface ClassMatrixPayload {
  readonly class_names: readonly string[];
  readonly counts: readonly (readonly number[])[];
}

export interface PictureStatisticsPayload {
  readonly path: string;
  readonly frame: number | null;
  readonly label: string;
  readonly finding_count: number;
  readonly kept_count: number;
  readonly kept_class_names: readonly string[];
  readonly best_confidence: number | null;
  readonly top_margin: number | null;
}

export interface PictureListsPayload {
  readonly most_kept: readonly PictureStatisticsPayload[];
  readonly empty: readonly PictureStatisticsPayload[];
  readonly ambiguous: readonly PictureStatisticsPayload[];
}

export interface ResultStatisticsPayload {
  readonly picture_count: number;
  readonly recognized_count: number;
  readonly finding_count: number;
  readonly kept_count: number;
  readonly rejected_count: number;
  readonly below_minimum_count: number;
  readonly empty_picture_count: number;
  readonly threshold_step_count: number;
  readonly overlap_threshold: number;
  readonly classes: readonly ClassStatisticsPayload[];
  readonly kept_count_distribution: readonly number[];
  readonly picture_lists: PictureListsPayload;
  readonly co_occurrence: ClassMatrixPayload;
  readonly overlaps: ClassMatrixPayload | null;
  readonly runner_ups: ClassMatrixPayload | null;
  readonly margins: HistogramPayload | null;
}

export interface ClassComparisonPayload {
  readonly class_name: string;
  readonly shown_count: number;
  readonly compared_count: number;
  readonly matched_count: number;
  readonly shown_only_count: number;
  readonly compared_only_count: number;
  readonly agreement: number | null;
  readonly mean_matched_overlap: number | null;
}

export interface PictureDisagreementPayload {
  readonly path: string;
  readonly frame: number | null;
  readonly label: string;
  readonly shown_count: number;
  readonly compared_count: number;
  readonly matched_count: number;
  readonly shown_only_count: number;
  readonly compared_only_count: number;
}

export interface ProfileComparisonPayload {
  readonly picture_count: number;
  readonly iou_threshold: number;
  readonly disagreeing_picture_count: number;
  readonly classes: readonly ClassComparisonPayload[];
  readonly pictures: readonly PictureDisagreementPayload[];
  readonly confusion: ClassMatrixPayload | null;
}

export interface StatisticsPayload {
  readonly model: string | null;
  readonly compared_model: string | null;
  /** Whether the current model settings are those of the shown results, so inferring all files completes them. */
  readonly is_pending_inferable: boolean;
  readonly task: TaskValue;
  readonly statistics: ResultStatisticsPayload | null;
  readonly comparison: ProfileComparisonPayload | null;
}

export interface ClassSetListEntry {
  readonly name: string;
  readonly saved_at: string;
  readonly is_readable: boolean;
  readonly class_names: readonly string[];
  readonly description: string;
}

export interface ClassSetPreview {
  readonly name: string;
  readonly classes: readonly ClassEntry[];
}

export interface DirectoryListing {
  readonly path: string;
  readonly parent: string | null;
  readonly directories: readonly string[];
  readonly files: readonly { readonly name: string; readonly kind: MediaKindValue }[];
  /** Folders and files left out, as their names are not valid Unicode. */
  readonly unnameable_count: number;
  readonly shortcuts: readonly { readonly name: string; readonly path: string }[];
}

export interface ExportFormat {
  readonly value: string;
  readonly label: string;
  readonly is_confidence_supported: boolean;
  readonly purpose: ExportPurposeValue;
  readonly group_label: string;
}

export type ExportPurposeValue = "annotations" | "crops" | "class_folders";

export type CropImageFormatValue = "jpeg" | "png";

export interface ExportChoice {
  readonly export_format: string;
  readonly output_directory: string;
  readonly is_confidence_included: boolean;
  readonly is_annotated_image_saved: boolean;
  readonly is_annotated_video_saved: boolean;
  readonly crop_image_format: CropImageFormatValue;
  readonly crop_margin_percent: number;
}

export interface ExportPreviewChoice {
  /** Folder the labels refer to the pictures from. */
  readonly output_directory: string;
  readonly export_format: string;
  readonly is_confidence_included: boolean;
  readonly crop_image_format: CropImageFormatValue;
  readonly crop_margin_percent: number;
}

export interface ExportPreviewRequest extends ExportPreviewChoice {
  readonly media: MediaKindValue;
  readonly listed_findings: readonly PictureFindings[] | null;
}

export interface LabelPreview {
  readonly file_name: string;
  readonly text: string;
  readonly is_shown_picture_only: boolean;
  readonly is_truncated: boolean;
}

export interface ExportRequest extends ExportChoice {
  readonly media: MediaKindValue;
  readonly listed_findings: readonly PictureFindings[] | null;
  readonly is_label_confidence_shown: boolean;
}

export interface ExportPlan {
  readonly model_name: string;
  readonly options_text: string;
  readonly task: TaskValue;
  readonly media: MediaKindValue;
  readonly picture_count: number;
  readonly pending_count: number;
  readonly is_pending_inferable: boolean;
  readonly issue: string;
  readonly formats: readonly ExportFormat[];
  readonly purposes: readonly { readonly value: ExportPurposeValue; readonly label: string; readonly description: string }[];
  readonly crop_image_formats: readonly { readonly value: CropImageFormatValue; readonly label: string }[];
  readonly default_directory: string;
}

export interface ReferenceDraft {
  readonly draft_id: string;
  readonly name: string;
  readonly width: number;
  readonly height: number;
}

export interface PictureFindings {
  readonly path: string;
  readonly frame: number | null;
  readonly indices: readonly number[];
}

export type WorkspaceTopic = "state" | "results" | "class_sets";

export type ServerEvent =
  | { readonly type: "changed"; readonly topics: readonly WorkspaceTopic[] }
  | { readonly type: "notice"; readonly level: "info" | "error"; readonly title: string; readonly message: string };
