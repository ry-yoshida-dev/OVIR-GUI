import type { RefObject } from "react";
import { api } from "@/api/client";
import type { CurrentPicture, FrameInstance, FramePayload } from "@/api/types";
import type { ShownPicture } from "@/domain/annotatedSnapshot";
import { usePreloadedSource } from "@/behaviors/usePreloadedSource";
import { BELOW_MINIMUM_OPACITY, type DisplayOptions } from "@/domain/displayOptions";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import { type ClassColors, classColorOf, comparedOf, labelOf, visibleInstancesOf } from "@/domain/frameView";
import { pictureKeyOf } from "@/domain/resultTable";
import { DEFAULT_TASK, taskViewOf } from "@/domain/taskViews";
import type { ViewerDrawing } from "./viewerDrawing";
import { BoxShape } from "./BoxShape";
import { MaskShape } from "./MaskShape";
import { MediaKindBadges } from "@/features/media/MediaKindBadges";
import { PlayerErrorBoundary } from "./PlayerErrorBoundary";
import { ScorePanel } from "@/features/findings/ScorePanel";
import { type HighlightedFinding, type VideoPlayback, VideoResultPlayer } from "@/features/playback/VideoResultPlayer";
import { ZoomableImage } from "./ZoomableImage";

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
}: ResultViewerProps) {
  const isPlayerShown = isVideoPlayerUsed && current !== null && current.kind === "video" && current.width !== null;
  const source = usePreloadedSource(sourceOf(current, isVideoPlayerUsed));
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
            <div className="small" style={{ color: "#aab0b8" }}>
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
  const isSourceOfCurrent = current.kind === "video" || source === sourceOf(current, isVideoPlayerUsed);
  const isFrameOfCurrent = isSourceOfCurrent && frame !== null && frame.path === current.path;
  const listedIndices =
    listed === null || !isFrameOfCurrent
      ? null
      : (listed.get(pictureKeyOf(frame.path, frame.result_frame)) ?? new Set<number>());
  const highlightedIndex =
    highlighted !== null && isFrameOfCurrent && highlighted.frame === frame.result_frame ? highlighted.index : null;
  const visible: FrameInstance[] = isFrameOfCurrent ? visibleInstancesOf(frame, listedIndices, options) : [];
  const compared = isFrameOfCurrent ? comparedOf(frame, options) : null;
  const comparedPrefix = compared === null ? "" : `${compared.model_name}: `;
  const scores = isFrameOfCurrent ? frame.scores : [];
  const colorOf = (className: string) => classColorOf(classColors, className);
  // While a drawing tool is on, clicks on results draw instead of selecting them.
  const isDrawing = drawing?.isDrawing ?? false;
  const isDrawingSaved =
    drawing?.picture?.path === current.path &&
    drawing.picture.frame === current.frame &&
    source === sourceOf(current, isVideoPlayerUsed);
  const selectFinding = (index: number) => {
    if (isFrameOfCurrent) onSelectFinding(frame.result_frame, index);
  };
  const resultNote = !isFrameOfCurrent
    ? ""
    : !frame.is_recognized
      ? " · not inferred"
      : frame.is_exact || frame.result_frame === null
        ? ""
        : ` · result of #${frame.result_frame}`;
  const frameNote =
    current.kind === "video" && current.frame !== null
      ? ` · #${current.frame}/${(current.frame_count ?? 1) - 1}${current.timestamp === null ? "" : ` (${current.timestamp})`}`
      : "";
  const countNote = scores.length > 0 ? "" : ` · ${visible.length} ${taskViewOf(frame?.task ?? DEFAULT_TASK).drawnShapeNoun}`;

  const renderInstance = (finding: FrameInstance, isHighlighted: boolean, scale: number) => {
    const color = finding.color ?? colorOf(finding.class_name);
    const isRejected = !finding.is_accepted;
    const hasMask = finding.polygons.length > 0;
    return (
      <g key={finding.index} opacity={finding.is_passing ? undefined : BELOW_MINIMUM_OPACITY}>
        {hasMask && options.isMaskShown && (
          <MaskShape
            polygons={finding.polygons}
            color={color}
            opacity={options.maskOpacity}
            isRejected={isRejected}
            isHighlighted={isHighlighted}
            lineWidth={Math.max(1, options.lineWidth - 1)}
            onClick={isDrawing ? undefined : () => selectFinding(finding.index)}
          />
        )}
        <BoxShape
          box={finding.box}
          color={color}
          role={isRejected ? "rejected" : "kept"}
          scale={scale}
          lineWidth={options.lineWidth}
          isFilled={options.isFilled && !hasMask}
          isHighlighted={isHighlighted && (!hasMask || !options.isMaskShown)}
          isBoxHidden={hasMask && options.isMaskShown && !options.isMaskBoxShown && !isHighlighted}
          label={labelOf(finding, options)}
          onClick={isDrawing ? undefined : () => selectFinding(finding.index)}
        />
      </g>
    );
  };

  return (
    <div style={{ position: "relative", flex: 1, minHeight: 0, display: "flex" }}>
      <ZoomableImage
        src={source}
        fitKey={current.path}
        width={current.width}
        height={current.height}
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
            {countNote}
            {resultNote}
            {isFrameOfCurrent && frame.outdated !== null && (
              <span style={{ color: "var(--warning)" }} title={`Inferred with other classes: ${frame.outdated}`}>
                {" "}
                ⚠ outdated
              </span>
            )}
          </span>
        }
      >
        {(scale) => (
          <>
            {compared?.findings.map((finding) => (
              <g key={`compared-${finding.index}`}>
                {finding.polygons.length > 0 && options.isMaskShown && (
                  <MaskShape
                    polygons={finding.polygons}
                    color={colorOf(finding.class_name)}
                    opacity={0}
                    isRejected={false}
                    isOutlineOnly
                    lineWidth={options.lineWidth}
                  />
                )}
                <BoxShape
                  box={finding.box}
                  color={colorOf(finding.class_name)}
                  role="compared"
                  scale={scale}
                  lineWidth={options.lineWidth}
                  isFilled={false}
                  label={labelOf(finding, options, comparedPrefix)}
                />
              </g>
            ))}
            {visible
              .filter((finding) => finding.index !== highlightedIndex)
              .map((finding) => renderInstance(finding, false, scale))}
            {visible
              .filter((finding) => finding.index === highlightedIndex)
              .map((finding) => renderInstance(finding, true, scale))}
            {drawing?.overlay(scale)}
          </>
        )}
      </ZoomableImage>
      {isFrameOfCurrent && (
        <ScorePanel
          frame={frame}
          listedIndices={listedIndices}
          options={options}
          classColors={classColors}
          onSelectFinding={selectFinding}
        />
      )}
    </div>
  );
}
