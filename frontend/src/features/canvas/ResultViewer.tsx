import { type ReactElement, type RefObject, useMemo } from "react";
import { api } from "@/api/client";
import type { CurrentPicture, FramePayload } from "@/api/types";
import type { ShownPicture } from "@/domain/annotatedSnapshot";
import { usePreloadedSource } from "@/behaviors/usePreloadedSource";
import type { DisplayOptions } from "@/domain/displayOptions";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import { type ClassColors, visibleInstancesOf } from "@/domain/frameView";
import { PictureFindingPainter } from "@/domain/pictureFindingPainter";
import { pictureKeyOf } from "@/domain/resultTable";
import { DEFAULT_TASK, taskViewOf } from "@/domain/taskViews";
import type { ViewerDrawing } from "./viewerDrawing";
import { MediaKindBadges } from "@/features/media/MediaKindBadges";
import { PlayerErrorBoundary } from "./PlayerErrorBoundary";
import { ScorePanel } from "@/features/findings/ScorePanel";
import { type HighlightedFinding, type VideoPlayback, VideoResultPlayer } from "@/features/playback/VideoResultPlayer";
import { ZoomableImage } from "./ZoomableImage";
import "./Canvas.css";

interface ResultViewerProps {
  readonly current: CurrentPicture | null;
  readonly frame: FramePayload | null;
  readonly videoResults: FrameResultIndex | null;
  readonly listed: Map<string, Set<number>> | null;
  readonly highlighted: HighlightedFinding | null;
  readonly options: DisplayOptions;
  readonly classColors: ClassColors;
  readonly playback: VideoPlayback;
  readonly isMediaEmpty: boolean;
  readonly isVideoPlayerUsed: boolean;
  readonly drawing?: ViewerDrawing | null;
  readonly shownPictureRef?: RefObject<ShownPicture | null>;
  readonly onSelectFinding: (resultFrame: number | null, index: number) => void;
  readonly onClearSelection: () => void;
  readonly onNavigate: (step: number) => void;
  readonly onStepFrame: (step: number) => void;
  readonly onVideoPlayerFailed: (error: Error) => void;
  readonly onUploadRequested: () => void;
  readonly onBrowseRequested: () => void;
}

const NO_INDICES: Set<number> = new Set();

function sourceOf(current: CurrentPicture | null, isVideoPlayerUsed: boolean): string | null {
  if (current === null) return null;
  if (current.kind === "video") {
    return isVideoPlayerUsed || current.frame === null ? null : api.frameUrl(current.path, current.frame, current.version);
  }
  return api.imageUrl(current.path, current.version);
}

export function ResultViewer({
  current,
  frame,
  videoResults,
  listed,
  highlighted,
  options,
  classColors,
  playback,
  isMediaEmpty,
  isVideoPlayerUsed,
  drawing = null,
  shownPictureRef,
  onSelectFinding,
  onClearSelection,
  onNavigate,
  onStepFrame,
  onVideoPlayerFailed,
  onUploadRequested,
  onBrowseRequested,
}: ResultViewerProps): ReactElement {
  const isPlayerShown = isVideoPlayerUsed && current !== null && current.kind === "video" && current.width !== null;
  const source = usePreloadedSource(sourceOf(current, isVideoPlayerUsed));
  const shownFrame =
    !isPlayerShown &&
    current !== null &&
    frame !== null &&
    frame.path === current.path &&
    (current.kind === "video" || source === sourceOf(current, isVideoPlayerUsed))
      ? frame
      : null;
  const listedIndices =
    listed === null || shownFrame === null
      ? null
      : (listed.get(pictureKeyOf(shownFrame.path, shownFrame.result_frame)) ?? NO_INDICES);
  const highlightedIndex =
    highlighted !== null && shownFrame !== null && highlighted.frame === shownFrame.result_frame ? highlighted.index : null;
  // While a drawing tool is on, clicks on results draw instead of selecting them.
  const isDrawing = drawing?.isDrawing ?? false;
  const painter = useMemo(
    () =>
      shownFrame === null
        ? null
        : new PictureFindingPainter(
            { frame: shownFrame, listedIndices, highlightedIndex, isSelectable: !isDrawing },
            options,
            classColors,
          ),
    [shownFrame, listedIndices, highlightedIndex, isDrawing, options, classColors],
  );
  if (isPlayerShown) {
    return (
      <PlayerErrorBoundary key={current.path} onError={onVideoPlayerFailed}>
        <VideoResultPlayer
          current={current}
          frame={frame !== null && frame.path === current.path ? frame : null}
          results={videoResults}
          listed={listed}
          highlighted={highlighted}
          options={options}
          classColors={classColors}
          playback={playback}
          onSelectFinding={onSelectFinding}
          onNavigate={onNavigate}
          onError={onVideoPlayerFailed}
        />
      </PlayerErrorBoundary>
    );
  }
  if (current === null || current.width === null || current.height === null || source === null) {
    return (
      <div className="empty-center">
        {isMediaEmpty ? (
          <div className="drop-zone">
            <MediaKindBadges />
            <div className="headline">Drop images, videos or folders here</div>
            <div className="small muted">
              Dropped files are uploaded to the server. Files already on the server can be opened by path.
            </div>
            <div className="row">
              <button onClick={onUploadRequested}>Upload Files…</button>
              <button onClick={onBrowseRequested}>Open from Server…</button>
            </div>
          </div>
        ) : current === null ? (
          <span>Select an image or a video.</span>
        ) : (
          <span>
            Cannot read {current.name}. {current.error}
          </span>
        )}
      </div>
    );
  }
  const visible = shownFrame === null ? [] : visibleInstancesOf(shownFrame, listedIndices, options);
  const scores = shownFrame === null ? [] : shownFrame.scores;
  const isDrawingSaved =
    drawing?.picture?.path === current.path &&
    drawing.picture.frame === current.frame &&
    source === sourceOf(current, isVideoPlayerUsed);
  const selectFinding = (index: number) => {
    if (shownFrame !== null) onSelectFinding(shownFrame.result_frame, index);
  };
  const resultNote =
    shownFrame === null
      ? ""
      : !shownFrame.is_recognized
        ? " · not inferred"
        : shownFrame.is_exact || shownFrame.result_frame === null
          ? ""
          : ` · result of #${shownFrame.result_frame}`;
  const frameNote =
    current.kind === "video" && current.frame !== null
      ? ` · #${current.frame}/${(current.frame_count ?? 1) - 1}${current.timestamp === null ? "" : ` (${current.timestamp})`}`
      : "";
  const countNote = scores.length > 0 ? "" : ` · ${visible.length} ${taskViewOf(frame?.task ?? DEFAULT_TASK).drawnShapeNoun}`;

  return (
    <div className="result-viewer">
      <ZoomableImage
        src={source}
        fitKey={current.path}
        width={current.width}
        height={current.height}
        painted={painter}
        onFindingClick={selectFinding}
        isDrawing={isDrawing}
        drawColor={drawing?.color}
        onDrawn={isDrawingSaved ? drawing?.onBox : undefined}
        onPointClicked={isDrawingSaved ? (drawing?.onPoint ?? undefined) : undefined}
        onBackgroundClick={onClearSelection}
        onEmptyClick={drawing?.onEmptyClick}
        banner={drawing?.hint ?? null}
        anchored={drawing?.anchored ?? null}
        shownPictureRef={shownPictureRef}
        onKeyDown={(event) => {
          const isVideo = current.kind === "video";
          if (event.key === "PageUp" || (!isVideo && event.key === "ArrowLeft")) {
            event.preventDefault();
            onNavigate(-1);
          } else if (event.key === "PageDown" || (!isVideo && event.key === "ArrowRight")) {
            event.preventDefault();
            onNavigate(1);
          } else if (isVideo && event.key === "ArrowLeft") {
            event.preventDefault();
            onStepFrame(event.shiftKey ? -10 : -1);
          } else if (isVideo && event.key === "ArrowRight") {
            event.preventDefault();
            onStepFrame(event.shiftKey ? 10 : 1);
          } else if (isVideo && event.key === "Home") {
            event.preventDefault();
            playback.onSeek(0, true);
          } else if (isVideo && event.key === "End") {
            event.preventDefault();
            playback.onSeek((current.frame_count ?? 1) - 1, true);
          }
        }}
        hud={
          <span>
            {" · "}
            {current.name} ({current.width}×{current.height}){frameNote}
            {current.is_brightness_adjusted && " · brightness adjusted"}
            {countNote}
            {resultNote}
            {shownFrame !== null && shownFrame.outdated !== null && (
              <span className="viewer-outdated" title={`Inferred with other classes: ${shownFrame.outdated}`}>
                {" "}
                ⚠ outdated
              </span>
            )}
          </span>
        }
      >
        {(scale) => drawing?.overlay(scale)}
      </ZoomableImage>
      {shownFrame !== null && (
        <ScorePanel
          frame={shownFrame}
          listedIndices={listedIndices}
          options={options}
          classColors={classColors}
          onSelectFinding={selectFinding}
        />
      )}
    </div>
  );
}
