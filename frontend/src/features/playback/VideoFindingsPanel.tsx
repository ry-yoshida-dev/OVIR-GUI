import { type ReactNode, useCallback, useMemo, useState } from "react";
import type { CurrentPicture, MediaEntry } from "@/api/types";
import type { FrameResultIndex } from "@/domain/frameResultIndex";
import type { ClassColors } from "@/domain/frameView";
import type { PlaybackPosition } from "@/domain/playbackPosition";
import { toggledMembership } from "@/domain/sets";
import { VideoEventBuilder } from "@/domain/videoEvents";
import { CountChart } from "./CountChart";
import { FrameFindings } from "./FrameFindings";
import { GapBridgingPicture } from "./GapBridgingPicture";
import { PlaybackCursor } from "./PlaybackCursor";
import { useFrameTimes } from "./useFrameTimes";
import { VideoEventTable } from "./VideoEventTable";
import { ExportGlyph } from "@/components/glyphs/ExportGlyph";
import { shortcutText } from "@/domain/shortcutText";
import { MediaKindGlyph } from "@/features/media/MediaKindGlyph";
import { NumberField } from "@/components/NumberField";
import { ResultsHeading } from "@/features/findings/ResultsHeading";

interface VideoFindingsPanelProps {
  readonly video: MediaEntry;
  readonly current: CurrentPicture | null;
  readonly results: FrameResultIndex | null;
  readonly position: PlaybackPosition;
  readonly isFollowingPlayer: boolean;
  readonly frameStep: number;
  readonly classColors: ClassColors;
  readonly isCollapsed: boolean;
  readonly onToggleCollapsed: () => void;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
  readonly exportCount: number;
  /** Why the videos cannot be exported now; null while they can. */
  readonly exportDisabledReason: string | null;
  /** Shown in place of the Export button while the videos are exported. */
  readonly exportProgress: ReactNode;
  /** Download of the last export of these media; null while there is none. */
  readonly lastExportLink: ReactNode;
  readonly onExport: () => void;
}

/**
 * Charts and lists the findings of one video, which stays shown while other media are open.
 */
export function VideoFindingsPanel({
  video,
  current,
  results,
  position,
  isFollowingPlayer,
  frameStep,
  classColors,
  isCollapsed,
  onToggleCollapsed,
  onSeek,
  exportCount,
  exportDisabledReason,
  exportProgress,
  lastExportLink,
  onExport,
}: VideoFindingsPanelProps): ReactNode {
  const [allowedMissCount, setAllowedMissCount] = useState(1);
  const [hiddenClasses, setHiddenClasses] = useState<ReadonlySet<string>>(new Set());
  const [hoveredClass, setHoveredClass] = useState<string | null>(null);
  const [pinnedClass, setPinnedClass] = useState<string | null>(null);
  const [isFollowing, setIsFollowing] = useState(true);
  const [isExplaining, setIsExplaining] = useState(false);
  const shownFrame = current === null ? null : (current.frame ?? 0);
  const playhead = useMemo(
    () => (shownFrame === null ? null : { position, isFollowingPlayer, shownFrame }),
    [position, isFollowingPlayer, shownFrame],
  );
  const frameCount = Math.max(1, current?.frame_count ?? video.frame_count ?? 1);
  const frameTimes = useFrameTimes(current ?? video);
  const summary = useMemo(
    () =>
      new VideoEventBuilder(
        results?.recognizedFrames ?? [],
        frameCount,
        results?.sampleStepOr(frameStep) ?? frameStep,
        allowedMissCount,
      ).build(),
    [results, frameCount, frameStep, allowedMissCount],
  );
  const listedEvents = useMemo(
    () => summary.events.filter((event) => !hiddenClasses.has(event.className)),
    [summary.events, hiddenClasses],
  );

  const toggleClass = useCallback(
    (className: string) =>
      setHiddenClasses((hidden) => toggledMembership(hidden, className)),
    [],
  );
  const pinClass = useCallback(
    (className: string) => setPinnedClass((pinned) => (pinned === className ? null : className)),
    [],
  );
  const focusedClass = hoveredClass ?? pinnedClass;

  return (
    <div className="video-findings">
      <ResultsHeading
        title="Videos"
        icon={<MediaKindGlyph kind="video" />}
        isCollapsed={isCollapsed} onToggle={onToggleCollapsed}>
        <span className="muted small results-heading-name" title={video.path}>
          {video.name}
        </span>
        <span className="grow" />
        <span className="muted small">
          {summary.events.length} events · {summary.recognizedCount} sampled frames
        </span>
        {lastExportLink}
        {exportProgress ?? (
          <button
            className="export-button"
            disabled={exportDisabledReason !== null}
            onClick={onExport}
            title={exportDisabledReason ?? `Export the kept findings of every video (${shortcutText("E")} when no images are open)`}
          >
            <ExportGlyph />
            Export {exportCount}
          </button>
        )}
      </ResultsHeading>
      {isCollapsed ? null : results === null || summary.recognizedCount === 0 ? (
        <div className="video-findings-empty muted">
          {results === null ? "Loading the results of this video…" : "No inferred frames yet. Infer every sampled frame to see them here."}
        </div>
      ) : (
        <>
          <div className="video-findings-tracks">
            {summary.tracks.length === 0 ? (
              <div className="video-findings-empty muted">Nothing kept on the inferred frames.</div>
            ) : (
              <>
                <CountChart
                  summary={summary}
                  frameCount={frameCount}
                  frameTimes={frameTimes}
                  classColors={classColors}
                  hiddenClasses={hiddenClasses}
                  focusedClass={focusedClass}
                  pinnedClass={pinnedClass}
                  onHoverClass={setHoveredClass}
                  onPinClass={pinClass}
                  onToggleClass={toggleClass}
                  onSeek={onSeek}
                />
                {playhead !== null && <PlaybackCursor playhead={playhead} frameCount={frameCount} />}
              </>
            )}
          </div>
          <div className="video-findings-now">
            {playhead === null ? (
              <span className="muted small">Click the chart or an event to open this video.</span>
            ) : (
              <FrameFindings playhead={playhead} results={results} frameTimes={frameTimes} classColors={classColors} />
            )}
          </div>
          <div className="video-findings-bar">
            <span className="small">Events</span>
            <span className="grow" />
            <label className="small" title="Scroll the event list to follow the playback position">
              <input type="checkbox" checked={isFollowing} onChange={(event) => setIsFollowing(event.target.checked)} />
              Scroll with playback
            </label>
            <span
              className="gap-bridging"
              onMouseEnter={() => setIsExplaining(true)}
              onMouseLeave={() => setIsExplaining(false)}
              onFocus={() => setIsExplaining(true)}
              onBlur={() => setIsExplaining(false)}
            >
              <span className="small muted">Join across</span>
              <NumberField
                value={allowedMissCount}
                minimum={0}
                maximum={1000}
                step={1}
                width={48}
                onCommit={(value) => setAllowedMissCount(Math.max(0, Math.round(value)))}
              />
              <span className="small muted">missed frames</span>
              {isExplaining && (
                <span className="gap-bridging-popover">
                  <GapBridgingPicture allowedMissCount={allowedMissCount} />
                </span>
              )}
            </span>
          </div>
          <VideoEventTable
            events={listedEvents}
            playhead={playhead}
            frameTimes={frameTimes}
            classColors={classColors}
            isFollowing={isFollowing}
            onHoverClass={setHoveredClass}
            onSeek={onSeek}
          />
        </>
      )}
    </div>
  );
}
