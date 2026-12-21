import { Component, type CSSProperties, type ReactNode } from "react";
import { Dialog } from "./Dialog";
import "./RenderErrorBoundary.css";

/** The window the fallback is shown in when the failed part was a dialog, so it can still be closed. */
interface FallbackDialog {
  readonly title: string;
  readonly onClose: () => void;
}

interface RenderErrorBoundaryProps {
  /** What failed, starting the message, such as "The setup". */
  readonly subject: string;
  /** Classes of the fallback, so that it takes the place of the failed part. */
  readonly className?: string;
  /** Sizes of the fallback computed at runtime, such as a pane's width. */
  readonly style?: CSSProperties;
  readonly dialog?: FallbackDialog;
  readonly children: ReactNode;
}

interface RenderErrorBoundaryState {
  error: Error | null;
}

/**
 * Keeps a failure while rendering a part of the interface to that part: shows the error in its place with a Retry
 * button that renders it again, instead of taking down the whole page.
 */
export class RenderErrorBoundary extends Component<RenderErrorBoundaryProps, RenderErrorBoundaryState> {
  state: RenderErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): RenderErrorBoundaryState {
    return { error };
  }

  render(): ReactNode {
    const { error } = this.state;
    if (error === null) return this.props.children;
    const { subject, className, style, dialog } = this.props;
    const fallback = (
      <div
        className={className === undefined ? "render-error" : `render-error ${className}`}
        style={style}
        role="alert"
      >
        <strong>{subject} stopped because of an error</strong>
        <span className="small">{error.message}</span>
        <button type="button" onClick={() => this.setState({ error: null })}>
          Retry
        </button>
      </div>
    );
    if (dialog === undefined) return fallback;
    return (
      <Dialog title={dialog.title} onClose={dialog.onClose} width={420}>
        {fallback}
      </Dialog>
    );
  }
}
