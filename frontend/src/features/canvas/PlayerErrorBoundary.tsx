import { Component, type ReactNode } from "react";

interface PlayerErrorBoundaryProps {
  readonly onError: (error: Error) => void;
  readonly children: ReactNode;
}

interface PlayerErrorBoundaryState {
  readonly isFailed: boolean;
}

export class PlayerErrorBoundary extends Component<PlayerErrorBoundaryProps, PlayerErrorBoundaryState> {
  state: PlayerErrorBoundaryState = { isFailed: false };

  static getDerivedStateFromError(): PlayerErrorBoundaryState {
    return { isFailed: true };
  }

  componentDidCatch(error: Error): void {
    this.props.onError(error);
  }

  render(): ReactNode {
    return this.state.isFailed ? null : this.props.children;
  }
}
