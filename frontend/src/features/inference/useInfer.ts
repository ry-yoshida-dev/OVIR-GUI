import { useCallback } from "react";
import { api } from "@/api/client";
import type { CurrentPicture, InferenceModeValue } from "@/api/types";
import type { PlaybackPosition } from "@/domain/playbackPosition";
import type { RunAction } from "@/behaviors/useActionRunner";

interface InferOptions {
  readonly mode: InferenceModeValue;
  readonly current: CurrentPicture | null;
  readonly position: PlaybackPosition;
  readonly runAction: RunAction;
  readonly onLiveStarted: (path: string) => void;
}

/**
 * Starts inference in the chosen mode; inferring every sampled frame of a video starts from the shown frame and
 * plays along with it.
 */
export function useInfer({
  mode,
  current,
  position,
  runAction,
  onLiveStarted,
}: InferOptions): () => void {
  const currentPath = current?.path ?? null;
  const currentFrame = current?.frame ?? null;
  const isVideo = current?.kind === "video";
  const inferAll = useCallback(async () => {
    const startFrame = isVideo ? (position.current() ?? currentFrame) : null;
    const isStarted = await runAction((isSkippingApproved) =>
      api.runAll(isSkippingApproved, startFrame),
    );
    if (isStarted && isVideo && currentPath !== null)
      onLiveStarted(currentPath);
  }, [isVideo, position, currentFrame, currentPath, runAction, onLiveStarted]);
  return useCallback(() => {
    switch (mode) {
      case "all":
        void inferAll();
        break;
      case "shown":
        void runAction(api.run);
        break;
      default: {
        const unknown: never = mode;
        throw new TypeError(`Unknown inference mode: ${String(unknown)}`);
      }
    }
  }, [mode, inferAll, runAction]);
}
