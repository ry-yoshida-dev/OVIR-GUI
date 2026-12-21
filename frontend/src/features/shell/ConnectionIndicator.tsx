import type { ReactNode } from "react";
import type { ConnectionState } from "@/state/useWorkspace";

interface ConnectionIndicatorProps {
  readonly connection: ConnectionState;
  readonly loadError: string | null;
}

/**
 * Warns while the view cannot be kept current: the connection is lost, or the server fails to answer.
 */
export function ConnectionIndicator({ connection, loadError }: ConnectionIndicatorProps): ReactNode {
  if (connection === "open" && loadError === null) return null;
  return connection === "open" ? (
    <span className="connection-lost" role="status" title={`The view may be out of date: ${loadError}`}>
      Cannot load the latest state — retrying…
    </span>
  ) : (
    <span
      className="connection-lost"
      role="status"
      title="The connection to the OVIR server was lost. The view will not update until it reconnects."
    >
      Server disconnected — reconnecting…
    </span>
  );
}
