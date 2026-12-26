import { type CSSProperties, memo, type ReactNode, useMemo, useRef, useState } from "react";
import { usePointerDrag } from "@/behaviors/usePointerDrag";
import type { FrameTimes } from "@/domain/frameTimes";
import { type ClassColors, classColorOf } from "@/domain/frameView";
import { countPathsOf } from "@/domain/countPaths";
import { countTicksOf } from "@/domain/countTicks";
import { countedNoun } from "@/domain/statisticsFormat";
import type { VideoEventSummary } from "@/domain/videoEvents";
import { formatSeconds, frameAtRatio, tickSecondsOf } from "@/domain/videoTime";

interface CountChartProps {
  readonly summary: VideoEventSummary;
  readonly frameCount: number;
  readonly frameTimes: FrameTimes;
  readonly classColors: ClassColors;
  readonly hiddenClasses: ReadonlySet<string>;
  readonly focusedClass: string | null;
  readonly pinnedClass: string | null;
  readonly onHoverClass: (className: string | null) => void;
  readonly onPinClass: (className: string) => void;
  readonly onToggleClass: (className: string) => void;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
}

interface TooltipRow {
  readonly className: string;
  readonly count: number;
}

interface CountScale {
  readonly maximum: number;
  readonly ticks: readonly number[];
}

const CHART_HEIGHT = 140;
// Hands the height to the legend, axis and plot styles, so that it has one source with the drawing computed here.
const CHART_HEIGHT_STYLE = { "--count-chart-height": `${CHART_HEIGHT}px` } as CSSProperties;
const PLOT_WIDTH = 1000;
const PLOT_TOP = 8;
const PLOT_BOTTOM = 4;
const TICK_TARGET_COUNT = 4;
const TOOLTIP_ROW_LIMIT = 8;
const TOOLTIP_FLIP_RATIO = 0.55;
const DIMMED_OPACITY = 0.16;
const FOCUSED_STROKE_WIDTH = 2.5;
const STROKE_WIDTH = 1.5;

function scaleOf(largestCount: number): CountScale {
  const ticks = countTicksOf(largestCount, TICK_TARGET_COUNT);
  return { maximum: ticks[ticks.length - 1] ?? 1, ticks };
}

function yOf(count: number, scale: CountScale): number {
  return PLOT_TOP + (1 - count / scale.maximum) * (CHART_HEIGHT - PLOT_TOP - PLOT_BOTTOM);
}

function nearestPositionOf(sampleFrames: readonly number[], frame: number): number {
  let low = 0;
  let high = sampleFrames.length - 1;
  while (low < high) {
    const middle = Math.floor((low + high + 1) / 2);
    if ((sampleFrames[middle] ?? 0) <= frame) low = middle;
    else high = middle - 1;
  }
  return low;
}

/**
 * Draws how many boxes of every class are kept on each sampled frame of a video on one shared axis, with one class
 * brought to the front together with its events.
 */
export const CountChart = memo(function CountChart({
  summary,
  frameCount,
  frameTimes,
  classColors,
  hiddenClasses,
  focusedClass,
  pinnedClass,
  onHoverClass,
  onPinClass,
  onToggleClass,
  onSeek,
}: CountChartProps): ReactNode {
  const plot = useRef<HTMLDivElement>(null);
  const [hoverPosition, setHoverPosition] = useState<number | null>(null);
  const { tracks, events, sampleFrames, sampleEndFrames } = summary;
  const { durationSeconds } = frameTimes;
  const xOf = (frame: number): number => (frame / frameCount) * PLOT_WIDTH;
  const scale = useMemo(() => scaleOf(Math.max(0, ...tracks.map((track) => track.peakCount))), [tracks]);
  const paths = useMemo(
    () =>
      new Map(
        tracks.map((track) => [
          track.className,
          countPathsOf(
            track,
            { sampleFrames, sampleEndFrames },
            (frame) => (frame / frameCount) * PLOT_WIDTH,
            (count) => yOf(count, scale),
          ),
        ]),
      ),
    [tracks, sampleFrames, sampleEndFrames, frameCount, scale],
  );
  const visibleTracks = tracks.filter((track) => !hiddenClasses.has(track.className));
  const focusedTrack = visibleTracks.find((track) => track.className === focusedClass) ?? null;
  const backgroundTracks = visibleTracks.filter((track) => track !== focusedTrack);
  const focusedColor = focusedTrack === null ? null : classColorOf(classColors, focusedTrack.className);

  const frameAt = (clientX: number): number => {
    const bounds = plot.current?.getBoundingClientRect();
    if (bounds === undefined || bounds.width <= 0) return 0;
    return frameAtRatio((clientX - bounds.left) / bounds.width, frameCount);
  };

  const drag = usePointerDrag<HTMLDivElement>({
    onDrag: (event) => onSeek(frameAt(event.clientX), false),
    onDrop: (event) => onSeek(frameAt(event.clientX), true),
  });

  const hoverFrame = hoverPosition === null ? null : (sampleFrames[hoverPosition] ?? null);
  const tooltipRows: TooltipRow[] =
    hoverPosition === null
      ? []
      : visibleTracks
          .map((track) => ({ className: track.className, count: track.counts[hoverPosition] ?? 0 }))
          .filter((row) => row.count > 0)
          .sort((left, right) => right.count - left.count || left.className.localeCompare(right.className))
          .slice(0, TOOLTIP_ROW_LIMIT);
  const hoverRatio = hoverFrame === null ? 0 : hoverFrame / frameCount;

  return (
    <div className="chart-grid" style={CHART_HEIGHT_STYLE}>
      <div className="track-corner" />
      <div className="track-ruler">
        {tickSecondsOf(durationSeconds).map((seconds) => (
          <span key={seconds} style={{ left: `${(frameTimes.frameAt(seconds) / frameCount) * 100}%` }}>
            {formatSeconds(seconds)}
          </span>
        ))}
      </div>
      <div className="chart-legend" onMouseLeave={() => onHoverClass(null)}>
        {tracks.map((track) => {
          const color = classColorOf(classColors, track.className);
          const isHidden = hiddenClasses.has(track.className);
          const classNames = [
            "chart-legend-row",
            isHidden ? "hidden" : "",
            track.className === focusedTrack?.className ? "focused" : "",
            track.className === pinnedClass ? "pinned" : "",
          ];
          return (
            <div
              key={track.className}
              className={classNames.filter((name) => name !== "").join(" ")}
              onMouseEnter={() => onHoverClass(track.className)}
            >
              <button
                className="chart-legend-toggle"
                aria-label={isHidden ? `Show ${track.className}` : `Hide ${track.className}`}
                aria-pressed={!isHidden}
                title={isHidden ? `Show ${track.className}` : `Hide ${track.className}`}
                onClick={() => onToggleClass(track.className)}
              >
                <span className="swatch" style={{ background: isHidden ? "transparent" : color, borderColor: color }} />
              </button>
              <button
                className="chart-legend-name"
                title={`${track.className}: ${countedNoun(track.eventCount, "event")} on ${countedNoun(track.keptSampleCount, "sampled frame")}, at most ${countedNoun(track.peakCount, "box", "boxes")} on one frame. Click to keep it in front.`}
                onClick={() => onPinClass(track.className)}
              >
                <span className="name">{track.className}</span>
                <span className="count">{track.eventCount}</span>
              </button>
            </div>
          );
        })}
      </div>
      <div className="chart-axis">
        {scale.ticks.map((tick) => (
          <span key={tick} className="chart-axis-label" style={{ top: yOf(tick, scale) }}>
            {tick}
          </span>
        ))}
      </div>
      <div
        ref={plot}
        className="chart-plot"
        onPointerDown={drag.onPointerDown}
        onPointerMove={(event) => {
          setHoverPosition(
            sampleFrames.length === 0 ? null : nearestPositionOf(sampleFrames, frameAt(event.clientX)),
          );
          drag.onPointerMove(event);
        }}
        onPointerUp={drag.onPointerUp}
        onPointerCancel={drag.onPointerCancel}
        onPointerLeave={() => setHoverPosition(null)}
      >
        <svg width="100%" height={CHART_HEIGHT} viewBox={`0 0 ${PLOT_WIDTH} ${CHART_HEIGHT}`} preserveAspectRatio="none">
          {scale.ticks.map((tick) => (
            <line
              key={tick}
              x1={0}
              x2={PLOT_WIDTH}
              y1={yOf(tick, scale)}
              y2={yOf(tick, scale)}
              stroke={tick === 0 ? "var(--border-strong)" : "var(--border)"}
              strokeWidth={1}
              vectorEffect="non-scaling-stroke"
            />
          ))}
          {focusedTrack !== null &&
            focusedColor !== null &&
            events
              .filter((event) => event.className === focusedTrack.className)
              .map((event) => (
                <rect
                  key={event.key}
                  x={xOf(event.startFrame)}
                  y={PLOT_TOP}
                  width={Math.max(1, xOf(event.shownEndFrame) - xOf(event.startFrame))}
                  height={yOf(0, scale) - PLOT_TOP}
                  fill={focusedColor}
                  opacity={0.1}
                />
              ))}
          {backgroundTracks.map((track) => (
            <path
              key={track.className}
              d={paths.get(track.className)?.line}
              fill="none"
              stroke={classColorOf(classColors, track.className)}
              strokeWidth={STROKE_WIDTH}
              strokeLinejoin="round"
              opacity={focusedTrack === null ? 0.9 : DIMMED_OPACITY}
              vectorEffect="non-scaling-stroke"
            />
          ))}
          {focusedTrack !== null && focusedColor !== null && (
            <>
              <path
                d={paths.get(focusedTrack.className)?.area}
                fill={focusedColor}
                opacity={0.14}
              />
              <path
                d={paths.get(focusedTrack.className)?.line}
                fill="none"
                stroke={focusedColor}
                strokeWidth={FOCUSED_STROKE_WIDTH}
                strokeLinejoin="round"
                vectorEffect="non-scaling-stroke"
              />
            </>
          )}
          {hoverFrame !== null && (
            <line
              x1={xOf(hoverFrame)}
              x2={xOf(hoverFrame)}
              y1={0}
              y2={CHART_HEIGHT}
              stroke="var(--text-muted)"
              strokeWidth={1}
              vectorEffect="non-scaling-stroke"
            />
          )}
        </svg>
        {hoverFrame !== null && (
          <div
            className={`chart-tooltip${hoverRatio > TOOLTIP_FLIP_RATIO ? " flipped" : ""}`}
            style={{ left: `${hoverRatio * 100}%` }}
          >
            <div className="chart-tooltip-time mono">
              {formatSeconds(frameTimes.secondsOf(hoverFrame))} · #{hoverFrame}
            </div>
            {tooltipRows.length === 0 ? (
              <div className="muted">nothing kept</div>
            ) : (
              tooltipRows.map((row) => (
                <div
                  key={row.className}
                  className={`chart-tooltip-row${row.className === focusedTrack?.className ? " focused" : ""}`}
                >
                  <span className="swatch" style={{ background: classColorOf(classColors, row.className) }} />
                  <span className="name">{row.className}</span>
                  <span className="mono">{row.count}</span>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
});
