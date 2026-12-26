import { type ReactNode, useMemo, useRef, useState } from "react";
import type {
  CurrentPicture,
  FramePayload,
  TimelinePayload,
  WorkspaceState,
} from "@/api/types";
import type { ShownPicture } from "@/domain/annotatedSnapshot";
import type { PicturePromptEditor } from "@/features/picture-prompts/usePicturePromptEditor";
import { viewerDrawingOf } from "@/features/picture-prompts/promptDrawing";
import type { DisplayOptions } from "@/domain/displayOptions";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import type { ClassColors } from "@/domain/frameView";
import type { TableRow } from "@/domain/resultTable";
import type { TaskView } from "@/domain/taskViews";
import { type CenterMode, CenterModeToggle } from "./CenterModeToggle";
import { ClassificationGallery } from "@/features/gallery/ClassificationGallery";
import { type GalleryHeaderSlots, GalleryHeaderSlotsContext } from "@/features/gallery/galleryHeaderSlots";
import { CopyPictureButton } from "@/features/canvas/CopyPictureButton";
import { SlidersGlyph } from "@/components/glyphs/SlidersGlyph";
import { PaneHeader } from "./PaneHeader";
import { PictureGallery } from "@/features/gallery/PictureGallery";
import { PopoverButton } from "@/components/PopoverButton";
import { RenderErrorBoundary } from "@/components/RenderErrorBoundary";
import { PromptToolbar } from "@/features/picture-prompts/PromptToolbar";
import { ResultViewer } from "@/features/canvas/ResultViewer";
import { VideoControls } from "@/features/playback/VideoControls";
import type {
  HighlightedFinding,
  VideoPlayback,
} from "@/features/playback/VideoResultPlayer";
import { ViewSettings } from "@/features/canvas/ViewSettings";

interface CanvasPaneProps {
  readonly state: WorkspaceState;
  readonly taskView: TaskView;
  readonly centerMode: CenterMode;
  readonly display: DisplayOptions;
  readonly current: CurrentPicture | null;
  readonly currentMediaIndex: number;
  readonly mediaCount: number;
  readonly rows: readonly TableRow[];
  readonly selectedRowKey: string | null;
  readonly highlighted: HighlightedFinding | null;
  readonly listed: Map<string, Set<number>> | null;
  readonly resultPictureKey: string | null;
  readonly classColors: ClassColors;
  readonly promptEditor: PicturePromptEditor;
  readonly frame: FramePayload | null;
  readonly videoResults: FrameResultIndex | null;
  readonly timeline: TimelinePayload | null;
  readonly playback: VideoPlayback;
  readonly isVideoPlayerUsed: boolean;
  readonly onCenterModeChange: (mode: CenterMode) => void;
  readonly onDisplayChange: (display: DisplayOptions) => void;
  readonly onNavigate: (step: number) => void;
  readonly onSelectRow: (row: TableRow) => void;
  readonly onSetAccepted: (rows: readonly TableRow[], isAccepted: boolean) => void;
  readonly onOpenPicture: (path: string, frame: number | null) => void;
  readonly onSelectFinding: (resultFrame: number | null, index: number) => void;
  readonly onClearSelection: () => void;
  readonly onStepFrame: (step: number) => void;
  readonly onVideoPlayerFailed: (error: Error) => void;
  readonly onRetryConversion: () => void;
  readonly onUploadRequested: () => void;
  readonly onBrowseRequested: () => void;
}

/**
 * Center pane showing either the gallery of every picture or the current picture with its findings.
 */
export function CanvasPane({
  state,
  taskView,
  centerMode,
  display,
  current,
  currentMediaIndex,
  mediaCount,
  rows,
  selectedRowKey,
  highlighted,
  listed,
  resultPictureKey,
  classColors,
  promptEditor,
  frame,
  videoResults,
  timeline,
  playback,
  isVideoPlayerUsed,
  onCenterModeChange,
  onDisplayChange,
  onNavigate,
  onSelectRow,
  onSetAccepted,
  onOpenPicture,
  onSelectFinding,
  onClearSelection,
  onStepFrame,
  onVideoPlayerFailed,
  onRetryConversion,
  onUploadRequested,
  onBrowseRequested,
}: CanvasPaneProps): ReactNode {
  const isGalleryShown =
    taskView.isGalleryAvailable && centerMode === "gallery";
  const shownPictureRef = useRef<ShownPicture | null>(null);
  const [countSlot, setCountSlot] = useState<HTMLElement | null>(null);
  const [sortSlot, setSortSlot] = useState<HTMLElement | null>(null);
  const headerSlots: GalleryHeaderSlots = useMemo(() => ({ count: countSlot, sort: sortSlot }), [countSlot, sortSlot]);
  return (
    <div className="pane pane-canvas">
      <PaneHeader
        title={
          isGalleryShown ? null : (current?.name ?? "No picture")
        }
        leading={
          taskView.isGalleryAvailable ? (
            <>
              <CenterModeToggle mode={centerMode} onChange={onCenterModeChange} />
              {isGalleryShown && <span ref={setCountSlot} className="pane-header-slot" />}
            </>
          ) : undefined
        }
        navigation={
          isGalleryShown || current === null
            ? undefined
            : {
                isFirst: currentMediaIndex <= 0,
                isLast:
                  currentMediaIndex < 0 ||
                  currentMediaIndex >= mediaCount - 1,
                onNavigate,
              }
        }
      >
        {isGalleryShown && <span ref={setSortSlot} className="pane-header-slot" />}
        {!isGalleryShown && (
          <CopyPictureButton
            shownPictureRef={shownPictureRef}
            isDisabled={
              current === null ||
              (current.kind === "video" && isVideoPlayerUsed)
            }
          />
        )}
        <PopoverButton
          className="sheet-button"
          panelClassName="view-settings-popover"
          label="View settings"
          title="How findings are drawn on the pictures"
          trigger={
            <>
              <SlidersGlyph />
              View
            </>
          }
        >
          <ViewSettings
            taskView={taskView}
            display={display}
            isComparisonAvailable={state.compared_profile_key !== null}
            onChange={onDisplayChange}
          />
        </PopoverButton>
      </PaneHeader>
      <div className="canvas-pane-body">
        <GalleryHeaderSlotsContext value={headerSlots}>
        <RenderErrorBoundary
          key={isGalleryShown ? "gallery" : "picture"}
          subject={isGalleryShown ? "The gallery" : "The picture"}
        >
          {isGalleryShown && taskView.task === "classification" ? (
            <ClassificationGallery
              rows={rows}
              options={display}
              media={state.media}
              currentPictureKey={resultPictureKey}
              selectedKey={selectedRowKey}
              classColors={classColors}
              onSelectRow={onSelectRow}
              onSetAccepted={onSetAccepted}
              onOpenPicture={onOpenPicture}
            />
          ) : isGalleryShown ? (
            <PictureGallery
              taskView={taskView}
              rows={rows}
              options={display}
              media={state.media}
              currentPictureKey={resultPictureKey}
              selectedKey={selectedRowKey}
              classColors={classColors}
              onSelectRow={onSelectRow}
              onSetAccepted={onSetAccepted}
              onOpenPicture={onOpenPicture}
            />
          ) : (
            <div className="center-stage">
              <PromptToolbar
                editor={promptEditor}
                classes={state.classes}
                frameStep={state.sampling.frame_step}
              />
              <ResultViewer
                current={current}
                frame={frame}
                videoResults={videoResults}
                listed={listed}
                highlighted={highlighted}
                options={display}
                classColors={classColors}
                playback={playback}
                isMediaEmpty={state.media.length === 0}
                isVideoPlayerUsed={isVideoPlayerUsed}
                drawing={viewerDrawingOf(promptEditor)}
                shownPictureRef={shownPictureRef}
                onSelectFinding={onSelectFinding}
                onClearSelection={onClearSelection}
                onNavigate={onNavigate}
                onStepFrame={onStepFrame}
                onVideoPlayerFailed={onVideoPlayerFailed}
                onUploadRequested={onUploadRequested}
                onBrowseRequested={onBrowseRequested}
              />
              {current !== null &&
                current.kind === "video" &&
                current.frame !== null && (
                  <VideoControls
                    current={current}
                    frame={current.frame}
                    timeline={
                      timeline !== null && timeline.path === current.path
                        ? timeline
                        : null
                    }
                    frameStep={state.sampling.frame_step}
                    isClassification={taskView.task === "classification"}
                    isPlaybackShown={!isVideoPlayerUsed}
                    onSeek={playback.onSeek}
                    onRetryConversion={onRetryConversion}
                  />
                )}
            </div>
          )}
        </RenderErrorBoundary>
        </GalleryHeaderSlotsContext>
      </div>
    </div>
  );
}
