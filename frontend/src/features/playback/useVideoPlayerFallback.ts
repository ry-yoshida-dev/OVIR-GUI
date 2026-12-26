import { useState } from "react";
import { api } from "@/api/client";
import type { CurrentPicture } from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";

export interface VideoPlayerFallback {
  readonly isVideoPlayerUsed: boolean;
  readonly onVideoPlayerFailed: (error: Error) => void;
  /** Asks the server again for a playable copy it could not make. */
  readonly onRetryConversion: () => void;
}

/**
 * Plays videos in the browser player while it can, falling back to frames decoded by the server once a source
 * fails, after asking the server to prepare a playable copy. A failed copy is told by the video controls.
 */
export function useVideoPlayerFallback(
  current: CurrentPicture | null,
  isDrawing: boolean,
  call: Call,
  warn: (text: string) => void,
): VideoPlayerFallback {
  const [unplayableSources, setUnplayableSources] = useState<
    ReadonlySet<string>
  >(new Set());
  const currentPath = current?.path ?? null;
  const playback = current?.playback ?? "none";
  // Without a copy the video itself is played, whether or not making one failed.
  const playedSource = `${currentPath}|${playback === "failed" ? "none" : playback}`;
  return {
    isVideoPlayerUsed:
      current?.kind === "video" &&
      currentPath !== null &&
      playback !== "preparing" &&
      !unplayableSources.has(playedSource) &&
      !isDrawing,
    onVideoPlayerFailed: (error) => {
      if (currentPath === null) return;
      const path = currentPath;
      setUnplayableSources((sources) => new Set([...sources, playedSource]));
      if (playback === "none") {
        void call(() => api.preparePlayback(path));
        return;
      }
      if (playback === "failed") return;
      warn(
        `The browser cannot play ${current?.name ?? path} (${error.message}); showing frames decoded by the server.`,
      );
    },
    onRetryConversion: () => {
      if (currentPath !== null) void call(() => api.preparePlayback(currentPath));
    },
  };
}
