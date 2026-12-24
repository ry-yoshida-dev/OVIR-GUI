import type { ReactNode } from "react";
import type { ConnectionState } from "@/state/useWorkspace";

interface ConnectionIndicatorProps {
  readonly connection: ConnectionState;
  readonly loadError: string | null;
  readonly refusal: string | null;
}

/**
 * Warns while the view cannot be kept current: the connection is lost, the server was started again and no
 * longer accepts this page, or it fails to answer.
 */
export function ConnectionIndicator({ connection, loadError, refusal }: ConnectionIndicatorProps): ReactNode {
  if (connection === "open" && loadError === null) return null;
  if (refusal !== null)
    return (
      <span className="connection-lost" role="status" title={refusal}>
        Server restarted — open the address printed in its terminal
      </span>
    );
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
