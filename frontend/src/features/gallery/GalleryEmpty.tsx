import type { ReactNode } from "react";

interface GalleryEmptyProps {
  /** Class of the gallery, so that the message fills its place. */
  readonly className: string;
  readonly text: string;
}

/**
 * What a gallery shows before it has any picture.
 */
export function GalleryEmpty({ className, text }: GalleryEmptyProps): ReactNode {
  return (
    <div className={className}>
      <div className="gallery-empty">{text}</div>
    </div>
  );
}
