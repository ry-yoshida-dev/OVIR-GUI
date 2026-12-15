import type { Notice } from "@/state/useWorkspace";

interface NoticesProps {
  readonly notices: readonly Notice[];
  readonly onDismiss: (id: number) => void;
}

/**
 * Stack of notices pushed by the server, each dismissed on its own.
 */
export function Notices({ notices, onDismiss }: NoticesProps) {
  if (notices.length === 0) return null;
  return (
    <div className="notices" role="status">
      {notices.map((notice) => (
        <div key={notice.id} className="notice">
          <div className="body">
            <div className="title">{notice.title}</div>
            {notice.message}
          </div>
          <button
            className="ghost icon"
            title="Dismiss"
            aria-label={`Dismiss the notice ${notice.title}`}
            onClick={() => onDismiss(notice.id)}
          >
            ✕
          </button>
        </div>
      ))}
    </div>
  );
}
