import { type ReactNode, useEffect } from "react";
import type { VideoEvent } from "@/domain/videoEvents";
import { type Playhead, usePlayedFrame } from "./usePlayedFrame";

/** Separates the keys of the events going on in what ActiveEvents reports. */
export const ACTIVE_KEY_SEPARATOR = "\n";

interface ActiveEventsProps {
  readonly playhead: Playhead;
  readonly events: readonly VideoEvent[];
  /** Receives the keys of the events going on, joined by ACTIVE_KEY_SEPARATOR; empty while none is. */
  readonly onChange: (keys: string) => void;
}

/**
 * Reports which events are going on at the frame in view, so that the table renders when they change rather than on
 * every played frame.
 */
export function ActiveEvents({ playhead, events, onChange }: ActiveEventsProps): ReactNode {
  const frame = usePlayedFrame(playhead);
  const keys = events
    .filter((event) => frame >= event.startFrame && frame < event.shownEndFrame)
    .map((event) => event.key)
    .join(ACTIVE_KEY_SEPARATOR);
  useEffect(() => onChange(keys), [keys, onChange]);
  return null;
}
