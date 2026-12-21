import type { ReactNode } from "react";
import type { Notice } from "@/state/useWorkspace";

interface NoticesProps {
  readonly notices: readonly Notice[];
  readonly onDismiss: (id: number) => void;
}

/**
 * Stack of notices pushed by the server and of errors with no control to show them at, each dismissed on its own.
 */
export function Notices({ notices, onDismiss }: NoticesProps): ReactNode {
  if (notices.length === 0) return null;
  return (
    <div className="notices" role="status">
      {notices.map((notice) => (
        <div key={notice.id} className={notice.title === "" ? "notice untitled" : "notice"}>
          <div className="body">
            {notice.title !== "" && <div className="title">{notice.title}</div>}
            {notice.message}
          </div>
          <button
            className="ghost icon"
            title="Dismiss"
            aria-label={`Dismiss the notice ${notice.title || notice.message}`}
            onClick={() => onDismiss(notice.id)}
          >
            ✕
          </button>
        </div>
      ))}
    </div>
  );
}
