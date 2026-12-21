import type { ReactNode } from "react";
import { Dialog } from "@/components/Dialog";
import { shortcutColumns } from "@/domain/shortcutList";
import { ShortcutGroupView } from "./ShortcutGroupView";

interface ShortcutsDialogProps {
  readonly onClose: () => void;
}

/** Every keyboard shortcut of the app, grouped by where it acts. */
export function ShortcutsDialog({ onClose }: ShortcutsDialogProps): ReactNode {
  const { left, right } = shortcutColumns();
  return (
    <Dialog title="Keyboard Shortcuts" onClose={onClose} width={820}>
      <div className="shortcut-columns">
        {[left, right].map((groups) => (
          <div key={groups[0]?.title}>
            {groups.map((group) => (
              <ShortcutGroupView key={group.title} group={group} />
            ))}
          </div>
        ))}
      </div>
      <div className="shortcut-note">Letters and Space act where the keyboard focus is, and never while typing in a field.</div>
    </Dialog>
  );
}
