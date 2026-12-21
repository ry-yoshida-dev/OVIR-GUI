import type { ReactNode } from "react";
import { type MediaNavigation, MediaStepper } from "@/features/media/MediaStepper";

interface PaneHeaderProps {
  readonly title: string;
  readonly leading?: ReactNode;
  readonly navigation?: MediaNavigation;
  readonly children?: ReactNode;
}

export function PaneHeader({ title, leading, navigation, children }: PaneHeaderProps): ReactNode {
  const heading = (
    <h2 className="pane-title" title={title}>
      {title}
    </h2>
  );
  return (
    <div className="pane-header">
      {leading}
      {navigation === undefined ? heading : <MediaStepper navigation={navigation}>{heading}</MediaStepper>}
      <span className="grow" />
      {children}
    </div>
  );
}
