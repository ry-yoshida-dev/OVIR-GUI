import { IndexBase, PlaybackState, type PlayerController, type PlayerSnapshot } from "@video-player-ui/core";
import {
  FrameCanvas,
  usePlayerController,
  usePlayerShortcut,
  VideoPlayer,
  type FrameDrawContext,
  type FramePointer,
} from "@video-player-ui/web";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/api/client";
import type { CurrentPicture, FramePayload } from "@/api/types";
import type { DisplayOptions } from "@/domain/displayOptions";
import { FindingPainter, type FrameScene } from "@/domain/findingPainter";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import type { ClassColors } from "@/domain/frameView";
import { visibleInstancesOf } from "@/domain/frameView";
import type { PlaybackPosition } from "@/domain/playbackPosition";
import { pictureKeyOf } from "@/domain/resultTable";
import { type LiveRun, LivePlaybackGate } from "./LivePlaybackGate";
import { ScorePanel } from "@/features/findings/ScorePanel";
import "./Playback.css";

export interface HighlightedFinding {
  readonly frame: number | null;
  readonly index: number;
}

export interface VideoPlayback {
  readonly position: PlaybackPosition;
  readonly live: LiveRun | null;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
  readonly onFollow: (frame: number, isStart: boolean) => void;
}

interface VideoResultPlayerProps {
  readonly current: CurrentPicture;
  readonly frame: FramePayload | null;
  readonly results: FrameResultIndex | null;
  readonly listed: Map<string, Set<number>> | null;
  readonly highlighted: HighlightedFinding | null;
  readonly options: DisplayOptions;
  readonly classColors: ClassColors;
  readonly playback: VideoPlayback;
  readonly onSelectFinding: (resultFrame: number | null, index: number) => void;
  readonly onNavigate: (step: number) => void;
  readonly onError: (error: Error) => void;
}

interface FindingsOverlayProps extends Omit<VideoResultPlayerProps, "onError"> {
  readonly onShownFrame: (frame: number) => void;
}

const PLAYBACK_REPORT_MILLISECONDS = 150;
const PLAYBACK_JUMP_SECONDS = 1;
const TIMELINE = { indexBase: IndexBase.ZERO };

function shownResultOf(
  results: FrameResultIndex | null,
  frame: FramePayload | null,
  timeId: number,
  isInterpolated: boolean,
): FramePayload | null {
  const indexed = results === null ? null : isInterpolated ? results.interpolatedAt(timeId) : results.resultAt(timeId);
  return indexed ?? (frame !== null && frame.frame === timeId && frame.is_exact ? frame : null);
}

function isLoaded(snapshot: PlayerSnapshot): boolean {
  return (
    snapshot.timeline !== null && snapshot.state !== PlaybackState.IDLE && snapshot.state !== PlaybackState.LOADING
  );
}

function FindingsOverlay({
  current,
  frame,
  results,
  listed,
  highlighted,
  options,
  classColors,
  playback,
  onSelectFinding,
  onNavigate,
  onShownFrame,
}: FindingsOverlayProps) {
  const { position, onSeek, onFollow } = playback;
  const controller: PlayerController = usePlayerController();
  const reportedFrame = useRef<number | null>(current.frame);
  const lastReportAt = useRef(0);
  const width = current.width ?? 1;
  const height = current.height ?? 1;
  const jumpFrames = Math.max(1, Math.round((current.fps ?? 30) * PLAYBACK_JUMP_SECONDS));
  const painter = useMemo(
    () => new FindingPainter(width, height, options, classColors),
    [width, height, options, classColors],
  );

  const sceneAt = useCallback(
    (timeId: number): FrameScene | null => {
      const shown = shownResultOf(results, frame, timeId, options.isInterpolated);
      if (shown === null || !shown.is_recognized) return null;
      return {
        frame: shown,
        listedIndices: listed === null ? null : (listed.get(pictureKeyOf(shown.path, shown.result_frame)) ?? new Set()),
        highlightedIndex: highlighted !== null && highlighted.frame === shown.result_frame ? highlighted.index : null,
      };
    },
    [results, frame, listed, highlighted, options.isInterpolated],
  );

  const draw = useCallback(
    ({ surface, transform, frame: presented }: FrameDrawContext) => {
      const scene = sceneAt(presented.timeId);
      if (scene !== null) painter.draw(surface, transform, scene);
    },
    [painter, sceneAt],
  );

  const onClick = useCallback(
    (pointer: FramePointer): boolean => {
      const scene = sceneAt(pointer.frame.timeId);
      if (scene === null) return false;
      const index = painter.findingAt(pointer.framePoint, scene);
      if (index === null) return false;
      controller.pause();
      onSelectFinding(scene.frame.result_frame, index);
      return true;
    },
    [controller, painter, sceneAt, onSelectFinding],
  );

  useEffect(() => {
    let previousState: PlaybackState | null = null;
    let playingFrame: number | null = null;
    let isPositioned = false;
    let isPositioning = false;
    let isDisposed = false;
    const report = (snapshot: PlayerSnapshot) => {
      const timeId = snapshot.timeId;
      if (isDisposed || timeId === null || !isLoaded(snapshot)) return;
      position.publish(timeId);
      if (!isPositioned) {
        isPositioned = true;
        const target = reportedFrame.current;
        if (target !== null && target !== timeId) {
          isPositioning = true;
          void controller
            .settledFrame()
            .then(() => controller.seekToTimeId(reportedFrame.current ?? target))
            .catch(() => undefined)
            .finally(() => {
              isPositioning = false;
              report(controller.getSnapshot());
            });
        }
      }
      if (isPositioning) return;
      const isPlaying = snapshot.state === PlaybackState.PLAYING;
      const wasPlaying = previousState === PlaybackState.PLAYING;
      previousState = snapshot.state;
      if (isPlaying) {
        const now = Date.now();
        if (now - lastReportAt.current >= PLAYBACK_REPORT_MILLISECONDS) {
          lastReportAt.current = now;
          onShownFrame(timeId);
        }
        const isJumped = playingFrame === null || timeId < playingFrame || timeId - playingFrame > jumpFrames;
        playingFrame = timeId;
        if (!wasPlaying || isJumped) {
          reportedFrame.current = timeId;
          onFollow(timeId, !wasPlaying);
        }
        return;
      }
      playingFrame = null;
      onShownFrame(timeId);
      if (timeId === reportedFrame.current && !wasPlaying) return;
      reportedFrame.current = timeId;
      onSeek(timeId, wasPlaying);
    };
    report(controller.getSnapshot());
    const unsubscribe = controller.subscribe(() => report(controller.getSnapshot()));
    return () => {
      isDisposed = true;
      unsubscribe();
    };
  }, [controller, onSeek, onFollow, onShownFrame, position, jumpFrames]);

  useEffect(() => {
    const target = current.frame;
    if (target === null || target === reportedFrame.current) return;
    reportedFrame.current = target;
    const snapshot = controller.getSnapshot();
    if (!isLoaded(snapshot)) return;
    if (snapshot.state === PlaybackState.PLAYING) controller.pause();
    if (snapshot.timeId !== target) void controller.seekToTimeId(target);
  }, [controller, current.frame]);

  usePlayerShortcut("PageUp", () => onNavigate(-1));
  usePlayerShortcut("PageDown", () => onNavigate(1));

  const [cursor, setCursor] = useState<string | undefined>(undefined);
  const onPointerMove = useCallback(
    (pointer: FramePointer) => {
      const scene = sceneAt(pointer.frame.timeId);
      setCursor(scene !== null && painter.findingAt(pointer.framePoint, scene) !== null ? "pointer" : undefined);
    },
    [sceneAt, painter],
  );

  return <FrameCanvas draw={draw} onClick={onClick} onPointerMove={onPointerMove} cursor={cursor} />;
}

export function VideoResultPlayer(props: VideoResultPlayerProps) {
  const { current, frame, results, listed, options, classColors, playback, onSelectFinding, onError, ...overlayProps } =
    props;
  const [shownFrame, setShownFrame] = useState<number | null>(current.frame);
  const source = useMemo(
    () => api.videoUrl(current.path, current.version, current.playback),
    [current.path, current.version, current.playback],
  );
  const shown = shownFrame === null ? null : shownResultOf(results, frame, shownFrame, options.isInterpolated);
  const listedIndices =
    shown === null || listed === null
      ? null
      : (listed.get(pictureKeyOf(shown.path, shown.result_frame)) ?? new Set<number>());
  const resultNote =
    shown === null || !shown.is_recognized
      ? "not inferred"
      : shown.result_frame === shownFrame
        ? `${visibleInstancesOf(shown, listedIndices, options).length} findings`
        : `interpolated from #${shown.result_frame}`;

  return (
    <div className="video-result-player">
      <VideoPlayer
        key={source}
        source={source}
        timeline={TIMELINE}
        framesPerSecond={current.fps ?? undefined}
        onError={onError}
        className="ovir-player"
      >
        <FindingsOverlay
          {...overlayProps}
          current={current}
          frame={frame}
          results={results}
          listed={listed}
          options={options}
          classColors={classColors}
          playback={playback}
          onSelectFinding={onSelectFinding}
          onShownFrame={setShownFrame}
        />
        <LivePlaybackGate
          live={playback.live}
          results={results}
          framesPerSecond={current.fps ?? 30}
          frameCount={current.frame_count ?? 1}
        />
        <div className="video-hud">
          {current.name} ({current.width}×{current.height}) · {resultNote}
          {shown !== null && shown.outdated !== null && (
            <span style={{ color: "var(--warning)" }} title={`Inferred with other classes: ${shown.outdated}`}>
              {" "}
              ⚠ outdated
            </span>
          )}
        </div>
      </VideoPlayer>
      {shown !== null && (
        <ScorePanel
          frame={shown}
          listedIndices={listedIndices}
          options={options}
          classColors={classColors}
          onSelectFinding={(index) => onSelectFinding(shown.result_frame, index)}
        />
      )}
    </div>
  );
}
