import type { ReactElement, ReactNode } from "react";

export interface MediaNavigation {
  readonly isFirst: boolean;
  readonly isLast: boolean;
  readonly onNavigate: (step: number) => void;
}

interface MediaStepperProps {
  readonly navigation: MediaNavigation;
  readonly children: ReactNode;
}

export function MediaStepper({ navigation, children }: MediaStepperProps): ReactElement {
  return (
    <div className="media-stepper">
      <button
        className="ghost icon"
        disabled={navigation.isFirst}
        title="Previous image or video (PageUp)"
        aria-label="Previous image or video"
        onClick={() => navigation.onNavigate(-1)}
      >
        ‹
      </button>
      {children}
      <button
        className="ghost icon"
        disabled={navigation.isLast}
        title="Next image or video (PageDown)"
        aria-label="Next image or video"
        onClick={() => navigation.onNavigate(1)}
      >
        ›
      </button>
    </div>
  );
}
