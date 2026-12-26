import { type KeyboardEvent, type ReactElement, type ReactNode, useLayoutEffect, useState } from "react";
import { useDismiss } from "@/behaviors/useDismiss";
import { restoreFocus } from "@/behaviors/useFocusScope";
import { useViewportPosition } from "@/behaviors/useViewportPosition";
import "./Menu.css";

export interface MenuEntry {
  readonly label: ReactNode;
  /** Line under the label telling what the item does. */
  readonly description?: string;
  /** Shown in place of the check mark column. */
  readonly icon?: ReactNode;
  readonly onSelect?: () => void;
  readonly isDisabled?: boolean;
  readonly isChecked?: boolean;
  readonly shortcut?: string;
  readonly isSeparator?: boolean;
  readonly control?: ReactNode;
}

interface MenuProps {
  readonly x: number;
  readonly y: number;
  // When true, `x` is where the right edge of the menu goes.
  readonly isEndAligned?: boolean;
  readonly entries: readonly MenuEntry[];
  readonly onClose: () => void;
}

const MENU_MARGINS = { near: 4, far: 4 };
const ITEM_SELECTOR = '[role^="menuitem"]:not([aria-disabled="true"])';

/** The item the key moves to, or undefined when the key does not move within a menu. */
function itemReachedBy(key: string, items: readonly HTMLElement[]): HTMLElement | undefined {
  const index = items.findIndex((item) => item === document.activeElement);
  switch (key) {
    case "ArrowDown":
      return items[(index + 1) % items.length];
    case "ArrowUp":
      return items.at(index <= 0 ? -1 : index - 1);
    case "Home":
      return items[0];
    case "End":
      return items.at(-1);
    default:
      return undefined;
  }
}

/**
 * Popup menu holding the focus while it is open; the arrow keys move through its items and Enter or Space chooses one.
 */
export function Menu({ x, y, isEndAligned = false, entries, onClose }: MenuProps): ReactElement {
  const { element: reference, position } = useViewportPosition<HTMLDivElement>(x, y, MENU_MARGINS, isEndAligned);
  const [previousFocus] = useState(() => document.activeElement);
  useDismiss([reference], onClose, { isDismissedOnBlur: true });
  useLayoutEffect(() => {
    reference.current?.focus();
    return () => restoreFocus(previousFocus);
  }, [reference, previousFocus]);

  const choose = (entry: MenuEntry) => {
    if (entry.isDisabled === true) return;
    // Given back before the choice, so that a dialog it opens knows where the focus was.
    restoreFocus(previousFocus);
    onClose();
    entry.onSelect?.();
  };
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Tab") {
      event.preventDefault();
      onClose();
      return;
    }
    const item = itemReachedBy(event.key, [...event.currentTarget.querySelectorAll<HTMLElement>(ITEM_SELECTOR)]);
    if (item === undefined) return;
    event.preventDefault();
    item.focus();
  };

  return (
    <div
      className="menu"
      ref={reference}
      role="menu"
      tabIndex={-1}
      style={position}
      onContextMenu={(event) => event.preventDefault()}
      onKeyDown={onKeyDown}
    >
      {entries.map((entry, index) =>
        entry.isSeparator === true ? (
          <div key={index} className="menu-separator" role="separator" />
        ) : entry.control !== undefined ? (
          <div key={index} className="menu-item menu-control" role="none">
            <span style={{ width: 12 }} />
            <span>{entry.label}</span>
            <span className="menu-control-slot">{entry.control}</span>
          </div>
        ) : (
          <div
            key={index}
            className={`menu-item${entry.isDisabled === true ? " disabled" : ""}${entry.description === undefined ? "" : " described"}`}
            role={entry.isChecked === undefined ? "menuitem" : "menuitemcheckbox"}
            aria-checked={entry.isChecked}
            aria-disabled={entry.isDisabled === true}
            tabIndex={-1}
            onClick={() => choose(entry)}
            onKeyDown={(event) => {
              if (event.key !== "Enter" && event.key !== " ") return;
              event.preventDefault();
              choose(entry);
            }}
          >
            {entry.icon ?? <span style={{ width: 12 }}>{entry.isChecked === true ? "✓" : ""}</span>}
            {entry.description === undefined ? (
              <span>{entry.label}</span>
            ) : (
              <span className="menu-item-text">
                <span>{entry.label}</span>
                <span className="menu-item-description">{entry.description}</span>
              </span>
            )}
            {entry.shortcut !== undefined && <span className="shortcut">{entry.shortcut}</span>}
          </div>
        ),
      )}
    </div>
  );
}

/** Opens one menu at a time; `element` is the open menu, to be rendered by the caller. */
export interface MenuOpener {
  readonly element: ReactElement | null;
  /** Opens a menu at a point of the viewport. */
  readonly open: (x: number, y: number, entries: readonly MenuEntry[]) => void;
  /**
   * Opens a menu under an element, such as the button that opens it. Entries that take time to find out replace the
   * first ones once they are complete, unless the menu was closed.
   */
  readonly openBelow: (target: HTMLElement, entries: readonly MenuEntry[], completed?: Promise<readonly MenuEntry[]>) => void;
  /** Opens a menu under an element, its right edge under the right edge of the element. */
  readonly openBelowEnd: (target: HTMLElement, entries: readonly MenuEntry[]) => void;
}

interface OpenMenu {
  readonly x: number;
  readonly y: number;
  readonly isEndAligned: boolean;
  readonly entries: readonly MenuEntry[];
}

export function useMenu(): MenuOpener {
  const [menu, setMenu] = useState<OpenMenu | null>(null);
  const element =
    menu === null ? null : (
      <Menu x={menu.x} y={menu.y} isEndAligned={menu.isEndAligned} entries={menu.entries} onClose={() => setMenu(null)} />
    );
  const open = (x: number, y: number, entries: readonly MenuEntry[]) => setMenu({ x, y, isEndAligned: false, entries });
  const openBelow = (
    target: HTMLElement,
    entries: readonly MenuEntry[],
    completed?: Promise<readonly MenuEntry[]>,
  ) => {
    const bounds = target.getBoundingClientRect();
    const opened: OpenMenu = { x: bounds.left, y: bounds.bottom + 2, isEndAligned: false, entries };
    setMenu(opened);
    void completed?.then((completeEntries) =>
      setMenu((current) => (current === opened ? { ...opened, entries: completeEntries } : current)),
    );
  };
  const openBelowEnd = (target: HTMLElement, entries: readonly MenuEntry[]) => {
    const bounds = target.getBoundingClientRect();
    setMenu({ x: bounds.right, y: bounds.bottom + 2, isEndAligned: true, entries });
  };
  return { element, open, openBelow, openBelowEnd };
}
