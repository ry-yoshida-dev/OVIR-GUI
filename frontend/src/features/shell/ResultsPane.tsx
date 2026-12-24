import type { ReactNode } from "react";
import { api } from "@/api/client";
import type {
  CurrentPicture,
  MediaEntry,
  MediaKindValue,
  ResultsPayload,
  TaskValue,
  WorkspaceState,
} from "@/api/types";
import type { Call, RunAction } from "@/behaviors/useActionRunner";
import type { LayoutState } from "@/state/useLayoutState";
import type { ResultRows } from "@/state/useResultRows";
import type { ReviewDraft } from "@/features/review/useReviewDraft";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import type { ClassColors } from "@/domain/frameView";
import type { PlaybackPosition } from "@/domain/playbackPosition";
import type { TableRow } from "@/domain/resultTable";
import type { TaskView } from "@/domain/taskViews";
import { busyReasonOf } from "@/domain/busyReason";
import { shortcutText } from "@/domain/shortcutText";
import { UndoRedoButtons } from "@/components/UndoRedoButtons";
import { FindingsGlyph } from "@/components/glyphs/FindingsGlyph";
import { StatisticsGlyph } from "@/components/glyphs/StatisticsGlyph";
import { PaneHeader } from "./PaneHeader";
import { ProfileTable } from "@/features/findings/ProfileTable";
import { ResultTable } from "@/features/findings/ResultTable";
import { ReviewPanel } from "@/features/review/ReviewPanel";
import { Section } from "@/components/Section";
import { Splitter } from "@/components/Splitter";
import { VideoFindingsPanel } from "@/features/playback/VideoFindingsPanel";
import { ExportProgress } from "@/features/export/ExportProgress";
import { LastExportLink } from "@/features/export/LastExportLink";

interface ResultsPaneProps {
  readonly state: WorkspaceState;
  readonly task: TaskValue;
  readonly taskView: TaskView;
  readonly layoutState: LayoutState;
  readonly review: ReviewDraft;
  readonly markedResults: ResultsPayload | null;
  readonly resultRows: ResultRows;
  readonly isImageResultsShown: boolean;
  readonly hasVideos: boolean;
  readonly resultPictureKey: string | null;
  readonly classColors: ClassColors;
  readonly chartedVideo: MediaEntry | null;
  readonly chartedCurrent: CurrentPicture | null;
  readonly chartedVideoResults: FrameResultIndex | null;
  readonly position: PlaybackPosition;
  readonly isVideoPlayerUsed: boolean;
  readonly call: Call;
  readonly runAction: RunAction;
  readonly onToggleStatistics: () => void;
  readonly onOpenExport: (media: MediaKindValue) => void;
  readonly onSelectRow: (row: TableRow) => void;
  readonly onSetAccepted: (rows: readonly TableRow[], isAccepted: boolean) => void;
  readonly onSeekChartedVideo: (frame: number, isFinal: boolean) => void;
}

/**
 * Right pane listing the stored inference profiles, the review charts and the result tables.
 */
export function ResultsPane({
  state,
  task,
  taskView,
  layoutState,
  review,
  markedResults,
  resultRows,
  isImageResultsShown,
  hasVideos,
  resultPictureKey,
  classColors,
  chartedVideo,
  chartedCurrent,
  chartedVideoResults,
  position,
  isVideoPlayerUsed,
  call,
  runAction,
  onToggleStatistics,
  onOpenExport,
  onSelectRow,
  onSetAccepted,
  onSeekChartedVideo,
}: ResultsPaneProps): ReactNode {
  const { layout, isCollapsed, toggleSection, splitterOf } = layoutState;
  const { reviewFilter } = review;
  const busyReason = busyReasonOf(state);
  // The running export stands in for the Export button of its media kind.
  const exportProgressOf = (media: MediaKindValue) =>
    state.export_progress?.media === media ? (
      <ExportProgress activity={state.export_progress} onCancel={() => void call(() => api.cancelExport())} />
    ) : null;
  const lastExportLinkOf = (media: MediaKindValue) =>
    state.last_export?.media === media && state.export_progress === null ? (
      <LastExportLink lastExport={state.last_export} />
    ) : null;
  return (
    <div className="pane" style={{ width: layout.rightWidth, flex: "none" }}>
      <PaneHeader title="Results">
        <button
          className="sheet-button"
          onClick={onToggleStatistics}
          title={`Statistics and class minimums (${shortcutText("I")})`}
        >
          <StatisticsGlyph />
          Statistics
        </button>
      </PaneHeader>
      <div
        className="pane-region"
        style={
          isCollapsed("models")
            ? { flex: "none" }
            : isCollapsed("results")
              ? undefined
              : { height: layout.profileHeight, flex: "none" }
        }
      >
        <ProfileTable
          profiles={state.profiles}
          shownKey={state.shown_profile_key}
          comparedKey={state.compared_profile_key}
          onSelect={(key) => void call(() => api.selectProfile(key))}
          onRemove={(keys) => void call(() => api.removeProfiles(keys))}
          busyReason={busyReason}
          isCollapsed={isCollapsed("models")}
          onToggleCollapsed={() => toggleSection("models")}
          onUpdateOutdated={() => void runAction(api.updateOutdated)}
        />
      </div>
      {!isCollapsed("models") && !isCollapsed("results") && (
        <Splitter
          isHorizontal
          label="Height of the model list"
          {...splitterOf("profileHeight")}
        />
      )}
      <div
        className="pane-region results-panel"
        style={isCollapsed("results") ? { flex: "none" } : undefined}
      >
        <Section
          title={taskView.resultTitle}
          icon={<FindingsGlyph />}
          isCollapsed={isCollapsed("results")}
          onToggle={() => toggleSection("results")}
          isStretched
          isFlush
          actions={
            <UndoRedoButtons
              history={state.acceptance_history}
              onUndo={() => void call(() => api.undoAcceptance())}
              onRedo={() => void call(() => api.redoAcceptance())}
            />
          }
        >
          {state.model.tuning.is_minimum_confidence_shown &&
            reviewFilter !== null && (
              <>
                <div
                  className="review-area"
                  style={
                    isCollapsed("review")
                      ? undefined
                      : { height: layout.reviewHeight }
                  }
                >
                  <ReviewPanel
                    classes={state.classes}
                    results={markedResults}
                    reviewFilter={reviewFilter}
                    thresholds={review.thresholds.value ?? state.thresholds}
                    suppression={
                      review.suppression.value ?? state.suppression
                    }
                    standardMinimum={state.standard_minimum}
                    standardOverlap={state.standard_overlap_threshold}
                    isScoreBased={taskView.isScoreBased}
                    isCollapsed={isCollapsed("review")}
                    onToggleCollapsed={() => toggleSection("review")}
                    onThresholdsChange={review.thresholds.change}
                    onSuppressionChange={review.suppression.change}
                  />
                </div>
                {!isCollapsed("review") && (
                  <Splitter
                    isHorizontal
                    label="Height of the review"
                    {...splitterOf("reviewHeight")}
                  />
                )}
              </>
            )}
          {isImageResultsShown && (
            <div
              className={`results-area${isCollapsed("image-results") ? " collapsed" : ""}`}
            >
              <ResultTable
                task={task}
                scope="images"
                title="Images"
                emptyText="Open images; their results are listed here as inference completes."
                isCollapsed={isCollapsed("image-results")}
                onToggleCollapsed={() => toggleSection("image-results")}
                rows={resultRows.images.listed}
                allRows={resultRows.images.inScope}
                filter={resultRows.filter}
                onFilterChange={resultRows.setFilter}
                order={resultRows.order}
                onOrderChange={resultRows.setOrder}
                currentPictureKey={resultPictureKey}
                selectedKey={resultRows.selectedRowKey}
                onSelectRow={onSelectRow}
                onSetAccepted={onSetAccepted}
                classColors={classColors}
                exportCount={resultRows.imageExportRows.length}
                exportDisabledReason={busyReason}
                exportProgress={exportProgressOf("image")}
                lastExportLink={lastExportLinkOf("image")}
                onExport={() => onOpenExport("image")}
              />
            </div>
          )}
          {isImageResultsShown &&
            hasVideos &&
            !isCollapsed("image-results") &&
            !isCollapsed("video-results") && (
              <Splitter
                isHorizontal
                label="Height of the video results"
                {...splitterOf("videoResultsHeight")}
              />
            )}
          {hasVideos && (
            <div
              className={`results-area${isCollapsed("video-results") ? " collapsed" : ""}`}
              style={
                isImageResultsShown &&
                !isCollapsed("image-results") &&
                !isCollapsed("video-results")
                  ? { flex: `0 1 ${layout.videoResultsHeight}px` }
                  : undefined
              }
            >
              {chartedVideo !== null && (
                <VideoFindingsPanel
                  video={chartedVideo}
                  current={chartedCurrent}
                  results={chartedVideoResults}
                  position={position}
                  isFollowingPlayer={isVideoPlayerUsed}
                  frameStep={state.sampling.frame_step}
                  classColors={classColors}
                  isCollapsed={isCollapsed("video-results")}
                  onToggleCollapsed={() => toggleSection("video-results")}
                  onSeek={onSeekChartedVideo}
                  exportCount={resultRows.videoExportRows.length}
                  exportDisabledReason={busyReason}
                  exportProgress={exportProgressOf("video")}
                  lastExportLink={lastExportLinkOf("video")}
                  onExport={() => onOpenExport("video")}
                />
              )}
            </div>
          )}
        </Section>
      </div>
    </div>
  );
}
