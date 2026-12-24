import { memo, type ReactNode, useEffect, useState } from "react";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import type { FrameTimes } from "@/domain/frameTimes";
import { type ClassColors, classColorOf } from "@/domain/frameView";
import type { VideoEvent } from "@/domain/videoEvents";
import { scrollTopShowing } from "@/domain/visibleRows";
import { ACTIVE_KEY_SEPARATOR, ActiveEvents } from "./ActiveEvents";
import type { Playhead } from "./usePlayedFrame";
import { VideoEventRow } from "./VideoEventRow";

interface VideoEventTableProps {
  readonly events: readonly VideoEvent[];
  readonly playhead: Playhead | null;
  readonly frameTimes: FrameTimes;
  readonly classColors: ClassColors;
  readonly isFollowing: boolean;
  readonly onHoverClass: (className: string | null) => void;
  readonly onSeek: (frame: number, isFinal: boolean) => void;
}

const ROW_HEIGHT = 24;
const OVERSCAN = 12;

/**
 * Events of a video in order of their start, drawing only the rows in view.
 */
export const VideoEventTable = memo(function VideoEventTable({
  events,
  playhead,
  frameTimes,
  classColors,
  isFollowing,
  onHoverClass,
  onSeek,
}: VideoEventTableProps): ReactNode {
  const [scroller, setScroller] = useState<HTMLElement | null>(null);
  const [table, setTable] = useState<HTMLElement | null>(null);
  const [header, setHeader] = useState<HTMLElement | null>(null);
  const [activeKeys, setActiveKeys] = useState("");
  const { first, last } = useVisibleRows(scroller, table, ROW_HEIGHT, events.length, OVERSCAN);
  const active = new Set(playhead === null || activeKeys === "" ? [] : activeKeys.split(ACTIVE_KEY_SEPARATOR));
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
          <col className="video-event-class-column" />
          <col className="video-event-start-column" />
          <col className="video-event-end-column" />
          <col className="video-event-length-column" />
          <col className="video-event-peak-column" />
          <col className="video-event-maximum-column" />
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
              frameTimes={frameTimes}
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
