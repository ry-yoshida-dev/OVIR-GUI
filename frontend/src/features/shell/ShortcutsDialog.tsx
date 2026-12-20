import { Fragment } from "react";
import { Dialog } from "@/components/Dialog";
import { type ShortcutGroup, shortcutColumns } from "@/domain/shortcutList";

interface ShortcutsDialogProps {
  readonly onClose: () => void;
}

function ShortcutGroupView({ group }: { readonly group: ShortcutGroup }) {
  return (
    <section className="shortcut-group">
      <h4>{group.title}</h4>
      {group.entries.map((entry) => (
        <div key={entry.action} className="shortcut-row">
          <span className="shortcut-keys">
            {entry.keys.map((way, wayIndex) => (
              <Fragment key={way.join(" ")}>
                {wayIndex > 0 && <span>or</span>}
                {way.map((key) => (
                  <kbd key={key}>{key}</kbd>
                ))}
              </Fragment>
            ))}
          </span>
          <span>{entry.action}</span>
        </div>
      ))}
    </section>
  );
}

/** Every keyboard shortcut of the app, grouped by where it acts. */
export function ShortcutsDialog({ onClose }: ShortcutsDialogProps) {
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
