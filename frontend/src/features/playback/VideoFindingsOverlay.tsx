import { PlaybackState, type PlayerController, type PlayerSnapshot } from "@video-player-ui/core";
import {
  FrameCanvas,
  usePlayerController,
  usePlayerShortcut,
  type FrameDrawContext,
  type FramePointer,
} from "@video-player-ui/web";
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FindingPainter, type FrameScene } from "@/domain/findingPainter";
import { pictureKeyOf } from "@/domain/resultTable";
import { shownVideoResultOf } from "@/domain/shownVideoResult";
import type { VideoResultPlayerProps } from "./VideoResultPlayer";

interface VideoFindingsOverlayProps extends Omit<VideoResultPlayerProps, "onError"> {
  readonly onShownFrame: (frame: number) => void;
}

const PLAYBACK_REPORT_MILLISECONDS = 150;
const PLAYBACK_JUMP_SECONDS = 1;

function isLoaded(snapshot: PlayerSnapshot): boolean {
  return (
    snapshot.timeline !== null && snapshot.state !== PlaybackState.IDLE && snapshot.state !== PlaybackState.LOADING
  );
}

/**
 * Draws the findings of each played frame over the video, selects the one clicked and reports the frame in view to
 * the server while playing, seeking or following.
 */
export function VideoFindingsOverlay({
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
}: VideoFindingsOverlayProps): ReactNode {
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
      const shown = shownVideoResultOf(results, frame, timeId, options.isInterpolated);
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
