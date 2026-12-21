import type { ReactNode } from "react";
import type { TaskValue } from "@/api/types";
import { shortcutText } from "@/domain/shortcutText";
import { taskViewOf } from "@/domain/taskViews";
import { BINDER_GEOMETRY, tabsWidthOf, tabXOf } from "@/domain/binderGeometry";
import { TaskGlyph } from "./TaskGlyph";

interface BinderTabsProps {
  readonly task: TaskValue;
  readonly tasks: readonly TaskValue[];
  /** Why the other tabs cannot be chosen now; null while they can. */
  readonly disabledReason: string | null;
  readonly onSelect: (task: TaskValue) => void;
}

export function BinderTabs({ task, tasks, disabledReason, onSelect }: BinderTabsProps): ReactNode {
  return (
    <div className="binder-tabs" role="tablist" aria-label="Task" style={{ width: tabsWidthOf(tasks.length) }}>
      {tasks.map((entry, index) => {
        const isActive = entry === task;
        const isDisabled = disabledReason !== null && !isActive;
        return (
          <button
            key={entry}
            role="tab"
            aria-selected={isActive}
            className={`binder-tab${isActive ? " active" : ""}`}
            style={{ left: tabXOf(index), width: BINDER_GEOMETRY.tabWidth }}
            disabled={isDisabled}
            title={isDisabled ? disabledReason : `${taskViewOf(entry).label} (${shortcutText(String(index + 1))})`}
            data-shortcut={index + 1}
            onClick={() => !isActive && onSelect(entry)}
          >
            <TaskGlyph task={entry} />
            <span className="label">{taskViewOf(entry).label}</span>
          </button>
        );
      })}
    </div>
  );
}
