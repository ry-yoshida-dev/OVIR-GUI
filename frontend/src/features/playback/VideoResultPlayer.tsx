import { IndexBase } from "@video-player-ui/core";
import { VideoPlayer } from "@video-player-ui/web";
import { type ReactNode, useMemo, useState } from "react";
import { api } from "@/api/client";
import type { CurrentPicture, FramePayload } from "@/api/types";
import type { DisplayOptions } from "@/domain/displayOptions";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import type { ClassColors } from "@/domain/frameView";
import { visibleInstancesOf } from "@/domain/frameView";
import type { PlaybackPosition } from "@/domain/playbackPosition";
import { pictureKeyOf } from "@/domain/resultTable";
import { shownVideoResultOf } from "@/domain/shownVideoResult";
import { countedNoun } from "@/domain/statisticsFormat";
import { type LiveRun, LivePlaybackGate } from "./LivePlaybackGate";
import { ScorePanel } from "@/features/findings/ScorePanel";
import { VideoFindingsOverlay } from "./VideoFindingsOverlay";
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

export interface VideoResultPlayerProps {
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

const TIMELINE = { indexBase: IndexBase.ZERO };

/**
 * Video in the browser player with the findings of each frame drawn over it, a note on the frame in view and its scores.
 */
export function VideoResultPlayer(props: VideoResultPlayerProps): ReactNode {
  const { current, frame, results, listed, options, classColors, playback, onSelectFinding, onError, ...overlayProps } =
    props;
  const [shownFrame, setShownFrame] = useState<number | null>(current.frame);
  const source = useMemo(
    () => api.videoUrl(current.path, current.version, current.playback),
    [current.path, current.version, current.playback],
  );
  const shown = shownFrame === null ? null : shownVideoResultOf(results, frame, shownFrame, options.isInterpolated);
  const listedIndices =
    shown === null || listed === null
      ? null
      : (listed.get(pictureKeyOf(shown.path, shown.result_frame)) ?? new Set<number>());
  const resultNote =
    shown === null || !shown.is_recognized
      ? "not inferred"
      : shown.result_frame === shownFrame
        ? countedNoun(visibleInstancesOf(shown, listedIndices, options).length, "finding")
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
        <VideoFindingsOverlay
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
            <span className="video-hud-outdated" title={shown.outdated}>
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
