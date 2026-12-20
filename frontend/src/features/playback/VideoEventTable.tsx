import { memo, useEffect, useState } from "react";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import { type ClassColors, classColorOf } from "@/domain/frameView";
import type { VideoEvent } from "@/domain/videoEvents";
import { scrollTopShowing } from "@/domain/visibleRows";
import { type Playhead, usePlayedFrame } from "./usePlayedFrame";
import { VideoEventRow } from "./VideoEventRow";

interface VideoEventTableProps {
  readonly events: readonly VideoEvent[];
  readonly playhead: Playhead | null;
  readonly fps: number;
  readonly classColors: ClassColors;
  readonly isFollowing: boolean;
  readonly onHoverClass: (className: string | null) => void;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
}

interface ActiveEventsProps {
  readonly playhead: Playhead;
  readonly events: readonly VideoEvent[];
  readonly onChange: (keys: string) => void;
}

const ROW_HEIGHT = 24;
const OVERSCAN = 12;
const KEY_SEPARATOR = "\n";

/**
 * Reports which events are going on at the frame in view, so that the table renders when they change rather than on
 * every played frame.
 */
function ActiveEvents({ playhead, events, onChange }: ActiveEventsProps) {
  const frame = usePlayedFrame(playhead);
  const keys = events
    .filter((event) => frame >= event.startFrame && frame < event.shownEndFrame)
    .map((event) => event.key)
    .join(KEY_SEPARATOR);
  useEffect(() => onChange(keys), [keys, onChange]);
  return null;
}

/**
 * Events of a video in order of their start, drawing only the rows in view.
 */
export const VideoEventTable = memo(function VideoEventTable({
  events,
  playhead,
  fps,
  classColors,
  isFollowing,
  onHoverClass,
  onSeek,
}: VideoEventTableProps) {
  const [scroller, setScroller] = useState<HTMLElement | null>(null);
  const [table, setTable] = useState<HTMLElement | null>(null);
  const [header, setHeader] = useState<HTMLElement | null>(null);
  const [activeKeys, setActiveKeys] = useState("");
  const { first, last } = useVisibleRows(scroller, table, ROW_HEIGHT, events.length, OVERSCAN);
  const active = new Set(playhead === null ? [] : activeKeys.split(KEY_SEPARATOR));
  const firstActiveIndex = active.size === 0 ? -1 : events.findIndex((event) => active.has(event.key));

  useEffect(() => {
    if (!isFollowing || firstActiveIndex < 0 || scroller === null) return;
    const headerHeight = header?.offsetHeight ?? 0;
    const row = { top: headerHeight + firstActiveIndex * ROW_HEIGHT, height: ROW_HEIGHT };
    scroller.scrollTo({ top: scrollTopShowing(row, headerHeight, scroller) });
  }, [isFollowing, firstActiveIndex, scroller, header]);

  return (
    <div ref={setScroller} className="video-event-list">
      {playhead !== null && <ActiveEvents playhead={playhead} events={events} onChange={setActiveKeys} />}
      <table ref={setTable} className="data-table">
        <colgroup>
          <col style={{ width: "34%" }} />
          <col style={{ width: "16%" }} />
          <col style={{ width: "16%" }} />
          <col style={{ width: "12%" }} />
          <col style={{ width: "12%" }} />
          <col style={{ width: "10%" }} />
        </colgroup>
        <thead ref={setHeader}>
          <tr>
            <th>Class</th>
            <th>Start</th>
            <th>End</th>
            <th className="number">Length</th>
            <th className="number" title="Highest confidence in the event; click to jump to it">
              Peak
            </th>
            <th className="number" title="Most findings of the class on one frame">
              Max
            </th>
          </tr>
        </thead>
        <tbody>
          {first > 0 && (
            <tr style={{ height: first * ROW_HEIGHT }}>
              <td colSpan={6} className="spacer-cell" />
            </tr>
          )}
          {events.slice(first, last).map((event) => (
            <VideoEventRow
              key={event.key}
              event={event}
              height={ROW_HEIGHT}
              fps={fps}
              color={classColorOf(classColors, event.className)}
              isActive={active.has(event.key)}
              onHoverClass={onHoverClass}
              onSeek={onSeek}
            />
          ))}
          {last < events.length && (
            <tr style={{ height: (events.length - last) * ROW_HEIGHT }}>
              <td colSpan={6} className="spacer-cell" />
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
});
