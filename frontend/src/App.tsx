import { type ReactElement, useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/api/client";
import "@/features/shell/Shell.css";
import type { ClassDrawing, DrawingKindValue, TaskValue } from "@/api/types";
import { type AppDialog, AppDialogs } from "@/features/shell/AppDialogs";
import { AppMessageBand } from "@/features/shell/AppMessageBand";
import { BinderShape } from "@/features/shell/BinderShape";
import { BinderTabs } from "@/features/shell/BinderTabs";
import { CanvasPane } from "@/features/shell/CanvasPane";
import type { CenterMode } from "@/features/shell/CenterModeToggle";
import { ConnectionIndicator } from "@/features/shell/ConnectionIndicator";
import { DropOverlay } from "@/features/shell/DropOverlay";
import { useDialogs } from "@/components/DialogHost";
import { useMenu } from "@/components/Menu";
import { RenderErrorBoundary } from "@/components/RenderErrorBoundary";
import { KeyboardGlyph } from "@/components/glyphs/KeyboardGlyph";
import { Notices } from "@/features/shell/Notices";
import { ResultsPane } from "@/features/shell/ResultsPane";
import { SetupPane } from "@/features/shell/SetupPane";
import { Splitter } from "@/components/Splitter";
import { StatisticsDialog } from "@/features/statistics/StatisticsDialog";
import type { VideoPlayback } from "@/features/playback/VideoResultPlayer";
import { onUnplacedError, reportError } from "@/behaviors/errorReports";
import { useAppMessages } from "@/state/useAppMessages";
import { useActionRunner } from "@/behaviors/useActionRunner";
import { useEmbedding } from "@/features/embedding/useEmbedding";
import { useGlobalShortcuts } from "@/features/shell/useGlobalShortcuts";
import { useInfer } from "@/features/inference/useInfer";
import { useLayoutState } from "@/state/useLayoutState";
import { useMediaNavigation } from "@/features/media/useMediaNavigation";
import { MediaFilePickers } from "@/features/media/MediaFilePickers";
import { useMediaUpload } from "@/features/media/useMediaUpload";
import { useModelSelection } from "@/features/models/useModelSelection";
import { useWeightsAccessRequest } from "@/features/models/useWeightsAccessRequest";
import { usePicturePromptEditor } from "@/features/picture-prompts/usePicturePromptEditor";
import { usePlaybackSync } from "@/features/playback/usePlaybackSync";
import { useResultRows } from "@/state/useResultRows";
import { useReviewDraft } from "@/features/review/useReviewDraft";
import { useShownResults } from "@/state/useShownResults";
import { useStoredState } from "@/behaviors/useStoredState";
import { useTaskDisplayOptions } from "@/state/useTaskDisplayOptions";
import { useVideoPlayerFallback } from "@/features/playback/useVideoPlayerFallback";
import { useWorkspace } from "@/state/useWorkspace";
import {
  groupFindings,
  rowKeyOf,
  type TableRow,
} from "@/domain/resultTable";
import { busyReasonOf } from "@/domain/busyReason";
import { classColorsOf } from "@/domain/frameView";
import { type FieldGuards, oneOf } from "@/domain/guards";
import { TASK_ORDER, taskViewOf } from "@/domain/taskViews";

interface CenterLayout {
  readonly mode: CenterMode;
}

const DEFAULT_CENTER_LAYOUT: CenterLayout = { mode: "gallery" };
const CENTER_LAYOUT_FIELDS: FieldGuards<CenterLayout> = {
  mode: oneOf("gallery", "image"),
};
const NO_SUFFIXES: readonly string[] = [];

export function App(): ReactElement {
  const workspace = useWorkspace();
  const { state, results, resultsVersion, addNotice } = workspace;
  // Errors with nothing on screen to point at, such as a failed load nobody asked for, join the notices.
  useEffect(() => onUnplacedError((message) => addNotice("", message)), [addNotice]);
  const menu = useMenu();
  const layoutState = useLayoutState();
  const { layout, splitterOf } = layoutState;
  const [centerLayout, setCenterLayout] = useStoredState<CenterLayout>(
    "ovir-gui.center",
    DEFAULT_CENTER_LAYOUT,
    CENTER_LAYOUT_FIELDS,
  );
  const [openDialog, setOpenDialog] = useState<AppDialog | null>(null);
  const [isStatisticsOpen, setIsStatisticsOpen] = useState(false);

  const dialogs = useDialogs();
  const approveSkippingClasses = useCallback(
    (message: string) =>
      dialogs.confirm({
        title: "Skip reference-only classes?",
        message,
        confirmLabel: "Infer Without Them",
      }),
    [dialogs],
  );
  const { call, runAction } = useActionRunner(approveSkippingClasses);
  const dismissServerWarning = useCallback((serial: number) => void call(() => api.dismissWarning(serial)), [call]);
  const messages = useAppMessages(state?.status ?? null, state?.warning ?? null, dismissServerWarning);
  const { report, warn } = messages;
  const upload = useMediaUpload(warn, state?.accepted_suffixes ?? NO_SUFFIXES);
  const promptEditor = usePicturePromptEditor({ state, call });
  const modelSelector = useModelSelection(state, call);
  useWeightsAccessRequest(state?.inference.access_repository ?? null);
  const review = useReviewDraft(state, call);

  const frameStep = state?.sampling.frame_step ?? 1;
  const playbackSync = usePlaybackSync({
    serverCurrent: state?.current ?? null,
    frameStep,
    isRecognitionRunning: state?.is_busy ?? false,
    isAutoInferenceRunning:
      (state?.inference.is_auto ?? false) &&
      state?.inference.pause_reason === null,
    call,
  });
  const { current, position, live, show, seek, follow, startLive } =
    playbackSync;
  const currentPath = current?.path ?? null;
  const shown = useShownResults({
    state,
    results,
    resultsVersion,
    current,
    isLiveRunning: playbackSync.isLiveRunning,
    position,
    draftFilter: review.draftFilter,
  });
  const { chartedVideo, isChartedVideoCurrent, resultPictureKey } = shown;

  const task: TaskValue = state?.task.value ?? "detection";
  const [display, setDisplay] = useTaskDisplayOptions(task);
  const hasImages =
    state?.media.some((entry) => entry.kind === "image") ?? false;
  const hasVideos =
    state?.media.some((entry) => entry.kind === "video") ?? false;
  const isImageResultsShown = hasImages || !hasVideos;
  const resultRows = useResultRows({
    results: shown.markedResults,
    belowMinimum: display.belowMinimum,
    task,
  });
  const { selectedRow, setSelectedRowKey } = resultRows;
  const classColors = useMemo(() => classColorsOf(state?.classes ?? []), [state?.classes]);
  const playback: VideoPlayback = useMemo(
    () => ({ position, live, onSeek: seek, onFollow: follow }),
    [position, live, seek, follow],
  );
  const videoPlayer = useVideoPlayerFallback(
    current,
    promptEditor.isDrawing,
    call,
    warn,
  );

  const clearSelection = useCallback(
    () => setSelectedRowKey(null),
    [setSelectedRowKey],
  );
  const { orderedMedia, currentMediaIndex, showMedia, navigate } =
    useMediaNavigation(state?.media, currentPath, show, clearSelection);

  const chartedVideoPath = chartedVideo?.path ?? null;
  const seekChartedVideo = useCallback(
    (frame: number, isFinal: boolean) => {
      if (isChartedVideoCurrent || chartedVideoPath === null) seek(frame, isFinal);
      else show(chartedVideoPath, frame);
    },
    [isChartedVideoCurrent, chartedVideoPath, seek, show],
  );

  const busyReason = state === null ? null : busyReasonOf(state);
  const flushReview = review.flush;
  const selectTask = useCallback(
    (nextTask: TaskValue) => {
      if (state === null || nextTask === task) return;
      // The tab of a shortcut is disabled meanwhile; the key still says why nothing happens.
      if (busyReason !== null) {
        reportError(busyReason);
        return;
      }
      setSelectedRowKey(null);
      void call(async () => {
        await flushReview();
        await api.selectTask(nextTask);
      });
    },
    [state, busyReason, task, setSelectedRowKey, call, flushReview],
  );

  const infer = useInfer({
    mode: state?.inference.mode ?? "shown",
    current,
    position,
    runAction,
    onLiveStarted: startLive,
  });

  useEmbedding(state?.current?.path ?? null, state?.current?.frame ?? null);
  useGlobalShortcuts({
    onSelectTask: selectTask,
    onExport: () => {
      if (busyReason !== null) reportError(busyReason);
      else setOpenDialog({ kind: "export", media: isImageResultsShown ? "image" : "video" });
    },
    onToggleStatistics: () => setIsStatisticsOpen((isOpen) => !isOpen),
    onBrowse: () => setOpenDialog({ kind: "browse" }),
    onShowShortcuts: () => setOpenDialog({ kind: "shortcuts" }),
  });

  if (state === null) {
    return (
      <div className="empty-center connecting">
        {workspace.refusal ??
          (workspace.connection === "closed"
            ? "Cannot reach the OVIR server; retrying…"
            : workspace.loadError === null
              ? "Connecting…"
              : `Cannot load the workspace; retrying… (${workspace.loadError})`)}
      </div>
    );
  }

  const taskView = taskViewOf(task);
  const selectRow = (row: TableRow) => {
    setSelectedRowKey(row.key);
    if (
      row.path !== currentPath ||
      (row.frame !== null && row.frame !== (current?.frame ?? null))
    )
      show(row.path, row.frame);
  };
  const openPicture = (path: string, frame: number | null) => {
    setCenterLayout({ mode: "image" });
    show(path, frame);
  };
  const startDrawing = (kind: DrawingKindValue, className: string) => {
    if (state.picture_prompt === null) {
      reportError("Open a picture first; point, box and exemplar prompts are drawn on it.");
      return;
    }
    setCenterLayout({ mode: "image" });
    promptEditor.startDrawing(kind, className);
  };
  const showDrawing = (drawing: ClassDrawing, className: string) => {
    const objectId = drawing.kind === "mark" ? drawing.object_id : null;
    promptEditor.focusDrawing(drawing.kind, className, { path: drawing.path, frame: drawing.frame }, objectId);
    openPicture(drawing.path, drawing.frame);
  };
  const setAccepted = (targets: readonly TableRow[], isAccepted: boolean) => {
    void call(() => api.setAccepted(groupFindings(targets), isAccepted));
  };

  return (
    <div className="app">
      <div className="binder" data-task={task}>
        <BinderShape task={task} tasks={TASK_ORDER} />
        <div className="binder-band">
          <BinderTabs
            task={task}
            tasks={TASK_ORDER}
            disabledReason={busyReason}
            onSelect={selectTask}
          />
          <div className="binder-controls">
            <AppMessageBand messages={messages} upload={upload.progress} />
            <ConnectionIndicator
              connection={workspace.connection}
              loadError={workspace.loadError}
              refusal={workspace.refusal}
            />
            <button
              className="ghost small shortcuts-button"
              title="List the keyboard shortcuts (?)"
              onClick={() => setOpenDialog({ kind: "shortcuts" })}
            >
              <KeyboardGlyph />
              Shortcuts
              <kbd>?</kbd>
            </button>
          </div>
        </div>

        <div
          className="binder-sheet"
          role="tabpanel"
          aria-label={taskView.label}
        >
          <div className="sheet-main">
            <RenderErrorBoundary
              subject="The setup"
              className="pane"
              style={{ width: layout.sidebarWidth, flex: "none" }}
            >
              <SetupPane
                state={state}
                task={task}
                width={layout.sidebarWidth}
                orderedMedia={orderedMedia}
                currentPath={currentPath}
                modelSelector={modelSelector}
                call={call}
                isCollapsed={layoutState.isCollapsed}
                onToggleSection={layoutState.toggleSection}
                onReport={report}
                onOpenDialog={setOpenDialog}
                onOpenMenu={menu.openBelow}
                onUploadFiles={upload.chooseFiles}
                onUploadFolder={upload.chooseFolder}
                onShowMedia={showMedia}
                onStartDrawing={startDrawing}
                onShowDrawing={showDrawing}
                onInfer={infer}
                onCancel={() => void call(api.cancel)}
              />
            </RenderErrorBoundary>
            <Splitter label="Width of the setup" {...splitterOf("sidebarWidth")} />
            <RenderErrorBoundary subject="The pictures" className="pane pane-canvas">
              <CanvasPane
                state={state}
                taskView={taskView}
                centerMode={centerLayout.mode}
                display={display}
                current={current}
                currentMediaIndex={currentMediaIndex}
                mediaCount={orderedMedia.length}
                rows={resultRows.rows}
                selectedRowKey={resultRows.selectedRowKey}
                highlighted={
                  selectedRow?.kind === "finding" &&
                  selectedRow.path === currentPath
                    ? {
                        frame: selectedRow.frame,
                        index: selectedRow.finding.index,
                      }
                    : null
                }
                listed={resultRows.isFiltered ? resultRows.listed : null}
                resultPictureKey={resultPictureKey}
                classColors={classColors}
                promptEditor={promptEditor}
                frame={shown.markedFramePayload}
                videoResults={
                  isChartedVideoCurrent ? shown.chartedVideoResults : null
                }
                timeline={shown.timeline}
                playback={playback}
                isVideoPlayerUsed={videoPlayer.isVideoPlayerUsed}
                onCenterModeChange={(mode) => setCenterLayout({ mode })}
                onDisplayChange={setDisplay}
                onNavigate={navigate}
                onSelectRow={selectRow}
                onSetAccepted={setAccepted}
                onOpenPicture={openPicture}
                onSelectFinding={(resultFrame, index) => {
                  if (currentPath !== null)
                    setSelectedRowKey(rowKeyOf(currentPath, resultFrame, index));
                }}
                onClearSelection={clearSelection}
                onStepFrame={playbackSync.stepFrame}
                onVideoPlayerFailed={videoPlayer.onVideoPlayerFailed}
                onRetryConversion={videoPlayer.onRetryConversion}
                onUploadRequested={upload.chooseFiles}
                onBrowseRequested={() => setOpenDialog({ kind: "browse" })}
              />
            </RenderErrorBoundary>
            <Splitter label="Width of the results" {...splitterOf("rightWidth")} />
            <RenderErrorBoundary
              subject="The results"
              className="pane"
              style={{ width: layout.rightWidth, flex: "none" }}
            >
              <ResultsPane
                state={state}
                task={task}
                taskView={taskView}
                layoutState={layoutState}
                review={review}
                markedResults={shown.markedResults}
                resultRows={resultRows}
                isImageResultsShown={isImageResultsShown}
                hasVideos={hasVideos}
                resultPictureKey={resultPictureKey}
                classColors={classColors}
                chartedVideo={chartedVideo}
                chartedCurrent={isChartedVideoCurrent ? current : null}
                chartedVideoResults={shown.chartedVideoResults}
                position={position}
                isVideoPlayerUsed={videoPlayer.isVideoPlayerUsed}
                call={call}
                runAction={runAction}
                onToggleStatistics={() =>
                  setIsStatisticsOpen((isOpen) => !isOpen)
                }
                onOpenExport={(media) => setOpenDialog({ kind: "export", media })}
                onSelectRow={selectRow}
                onSetAccepted={setAccepted}
                onSeekChartedVideo={seekChartedVideo}
              />
            </RenderErrorBoundary>
          </div>
        </div>
      </div>

      <Notices
        notices={workspace.notices}
        onDismiss={workspace.dismissNotice}
      />

      {upload.isDragOver && (
        <DropOverlay uploadDirectory={state.upload_directory} />
      )}

      {isStatisticsOpen && (
        <RenderErrorBoundary
          subject="The statistics"
          dialog={{ title: "Statistics", onClose: () => setIsStatisticsOpen(false) }}
        >
          <StatisticsDialog
            refreshToken={`${state.status.serial}:${state.shown_profile_key}:${state.compared_profile_key}:${JSON.stringify(state.thresholds)}:${resultsVersion}`}
            thresholds={review.thresholds.value ?? state.thresholds}
            classColors={classColors}
            profiles={state.profiles}
            shownKey={state.shown_profile_key}
            comparedKey={state.compared_profile_key}
            onThresholdsChange={review.thresholds.change}
            onCompare={(key) => void call(() => api.compare(key))}
            onInferAll={() => void runAction((isSkippingApproved) => api.runAll(isSkippingApproved))}
            onOpenPicture={openPicture}
            onClose={() => setIsStatisticsOpen(false)}
          />
        </RenderErrorBoundary>
      )}

      <AppDialogs
        dialog={openDialog}
        state={state}
        classSetsVersion={workspace.classSetsVersion}
        imageExportRows={resultRows.imageExportRows}
        imageListedRows={resultRows.images.listed}
        videoExportRows={resultRows.videoExportRows}
        isLabelConfidenceShown={display.isConfidenceShown}
        call={call}
        runAction={runAction}
        onReport={report}
        onClose={() => setOpenDialog(null)}
      />

      <MediaFilePickers upload={upload} />
      {menu.element}
    </div>
  );
}
