import { Fragment, type ReactNode } from "react";
import type { ShortcutGroup } from "@/domain/shortcutList";

interface ShortcutGroupViewProps {
  readonly group: ShortcutGroup;
}

/** The shortcuts of one place in the app under its title, each with its keys and what it does. */
export function ShortcutGroupView({ group }: ShortcutGroupViewProps): ReactNode {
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
