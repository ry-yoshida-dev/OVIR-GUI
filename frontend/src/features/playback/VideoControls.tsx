import { type ReactNode, useEffect, useEffectEvent, useRef, useState } from "react";
import { api } from "@/api/client";
import type { CurrentPicture, TimelinePayload } from "@/api/types";
import { usePreloadedSource } from "@/behaviors/usePreloadedSource";
import { clamp } from "@/domain/numbers";
import { formatSeconds } from "@/domain/videoTime";
import { NumberField } from "@/components/NumberField";
import { useFrameTimes } from "./useFrameTimes";
import { VideoTimeline } from "./VideoTimeline";
import { WarningStrip } from "@/components/WarningStrip";

interface VideoControlsProps {
  readonly current: CurrentPicture;
  readonly frame: number;
  readonly timeline: TimelinePayload | null;
  readonly frameStep: number;
  readonly isClassification: boolean;
  readonly isPlaybackShown: boolean;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
  readonly onRetryConversion: () => void;
}

const SPEEDS = [0.25, 0.5, 1, 2, 4];
const MINIMUM_PLAY_INTERVAL_MILLISECONDS = 60;
const TIME_FRACTION_DIGITS = 2;

/**
 * Timeline of the shown video and, while the browser cannot play it, the controls that step through its sampled frames
 * and how far converting it for the browser is.
 */
export function VideoControls({
  current,
  frame,
  timeline,
  frameStep,
  isClassification: isTopClassBanded,
  isPlaybackShown,
  onSeek,
  onRetryConversion,
}: VideoControlsProps): ReactNode {
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [playedPath, setPlayedPath] = useState(current.path);
  const frameCount = current.frame_count ?? 1;
  const fps = current.fps ?? 30;
  const frameTimes = useFrameTimes(current);
  const lastFrame = frameCount - 1;

  if (playedPath !== current.path) {
    setPlayedPath(current.path);
    setIsPlaying(false);
  }

  const frameSource = isPlaybackShown ? api.frameUrl(current.path, frame, current.version) : null;
  const isFrameLoaded = usePreloadedSource(frameSource) === frameSource;
  const advancedAt = useRef(0);

  const playNextSample = useEffectEvent(() => {
    advancedAt.current = performance.now();
    const next = Math.floor(frame / frameStep) * frameStep + frameStep;
    if (next > lastFrame) {
      setIsPlaying(false);
      onSeek(lastFrame, true);
      return;
    }
    onSeek(next, true);
  });

  const interval = Math.max(MINIMUM_PLAY_INTERVAL_MILLISECONDS, (1000 * frameStep) / (fps * speed));
  // A frame stays until the server has sent it, so that a slow server delays playback instead of skipping pictures.
  useEffect(() => {
    if (!isPlaying || !isPlaybackShown || !isFrameLoaded) return;
    const elapsed = performance.now() - advancedAt.current;
    const timer = window.setTimeout(() => playNextSample(), Math.max(0, interval - elapsed));
    return () => window.clearTimeout(timer);
  }, [isPlaying, isPlaybackShown, isFrameLoaded, interval, frame]);

  const stepSampled = (direction: number) => {
    const base = Math.floor(frame / frameStep) * frameStep;
    const next = direction > 0 ? base + frameStep : frame > base ? base : base - frameStep;
    onSeek(clamp(next, 0, lastFrame), true);
  };

  return (
    <div className="video-controls">
      <VideoTimeline
        timeline={timeline}
        frameCount={frameCount}
        frame={frame}
        isTopClassBanded={isTopClassBanded}
        onSeek={onSeek}
      />
      {isPlaybackShown && (
      <div className="row">
        <button className="icon" onClick={() => onSeek(0, true)} aria-label="First frame" title="First frame (Home)">
          ⏮
        </button>
        <button className="icon" onClick={() => stepSampled(-1)} aria-label="Previous sampled frame" title="Previous sampled frame">
          ◀◀
        </button>
        <button className="icon primary" onClick={() => setIsPlaying((playing) => !playing)} aria-label={isPlaying ? "Pause" : "Play the sampled frames"} title="Play the sampled frames">
          {isPlaying ? "⏸" : "▶"}
        </button>
        <button className="icon" onClick={() => stepSampled(1)} aria-label="Next sampled frame" title="Next sampled frame">
          ▶▶
        </button>
        <button className="icon" onClick={() => onSeek(lastFrame, true)} aria-label="Last frame" title="Last frame (End)">
          ⏭
        </button>
        <select value={speed} onChange={(event) => setSpeed(Number(event.target.value))} aria-label="Playback speed" title="Playback speed">
          {SPEEDS.map((value) => (
            <option key={value} value={value}>
              {value}×
            </option>
          ))}
        </select>
        <span className="mono small">
          {formatSeconds(frameTimes.secondsOf(frame), TIME_FRACTION_DIGITS)} /{" "}
          {formatSeconds(frameTimes.durationSeconds, TIME_FRACTION_DIGITS)}
        </span>
        <span className="small muted">frame</span>
        <NumberField value={frame} minimum={0} maximum={lastFrame} step={1} width={76} onCommit={(value) => onSeek(Math.round(value), true)} />
        <span className="small muted">/ {lastFrame}</span>
      </div>
      )}
      {isPlaybackShown && current.playback === "failed" && (
        <WarningStrip action={<button onClick={onRetryConversion}>Retry</button>}>
          Could not convert the video for playback: {current.playback_failure}
        </WarningStrip>
      )}
      {isPlaybackShown && current.playback === "preparing" && (
        <div className="conversion-note" role="status">
          Converting the video for playback…
        </div>
      )}
    </div>
  );
}
