import { useSyncExternalStore } from "react";
import type { PlaybackPosition } from "@/domain/playbackPosition";

/**
 * Where the frame in view comes from: the player while it plays the video, the frame picked in the app otherwise.
 */
export interface Playhead {
  readonly position: PlaybackPosition;
  readonly isFollowingPlayer: boolean;
  readonly shownFrame: number;
}

/**
 * Frame in view. It renders its caller on every played frame, so only components that draw that frame call it.
 */
export function usePlayedFrame(playhead: Playhead): number {
  const playedFrame = useSyncExternalStore(playhead.position.subscribe, playhead.position.current);
  return (playhead.isFollowingPlayer ? playedFrame : null) ?? playhead.shownFrame;
}
