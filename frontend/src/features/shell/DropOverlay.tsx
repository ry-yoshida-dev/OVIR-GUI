import type { ReactNode } from "react";
import { MediaKindBadges } from "@/features/media/MediaKindBadges";

interface DropOverlayProps {
  readonly uploadDirectory: string;
}

/**
 * Covers the window while files are dragged over it.
 */
export function DropOverlay({ uploadDirectory }: DropOverlayProps): ReactNode {
  return (
    <div className="drop-overlay">
      <div className="card">
        <MediaKindBadges />
        <div className="drop-overlay-title">
          Drop images, videos or folders to upload and open them
        </div>
        <div className="hint">
          They are stored on the server in {uploadDirectory}
        </div>
      </div>
    </div>
  );
}
