import { useEffect, useEffectEvent } from "react";
import type { TaskValue } from "@/api/types";
import { startFrom } from "@/behaviors/errorReports";
import { isTyping } from "@/behaviors/typingTarget";
import { isAnyDialogOpen } from "@/components/Dialog";
import { TASK_ORDER } from "@/domain/taskViews";

interface GlobalShortcutHandlers {
  readonly onSelectTask: (task: TaskValue) => void;
  readonly onExport: () => void;
  readonly onToggleStatistics: () => void;
  readonly onBrowse: () => void;
  readonly onShowShortcuts: () => void;
}

const TASK_KEYS = ["1", "2", "3"];

/**
 * Handles the shortcuts of the whole window while no dialog is open: with Ctrl or Command, 1 to 3 pick a task, E
 * exports, I toggles the statistics and O opens media from the server; ? alone lists the shortcuts. The letters and ?
 * are left to fields being typed in.
 */
export function useGlobalShortcuts(handlers: GlobalShortcutHandlers): void {
  const handleKeyDown = useEffectEvent((event: KeyboardEvent) => {
    const isCommand = event.metaKey || event.ctrlKey;
    if (isAnyDialogOpen()) return;
    if (event.key === "?" && !isCommand && !event.altKey && !isTyping(event.target)) {
      event.preventDefault();
      handlers.onShowShortcuts();
      return;
    }
    if (!isCommand) return;
    const shortcutTask = TASK_ORDER[TASK_KEYS.indexOf(event.key)];
    if (shortcutTask !== undefined && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      // An error of the switch points at the tab of the task, as if it had been clicked.
      startFrom(document.querySelector(`[data-shortcut="${event.key}"]`));
      handlers.onSelectTask(shortcutTask);
      return;
    }
    if (isTyping(event.target)) return;
    const letterHandlers: Record<string, (() => void) | undefined> = {
      e: handlers.onExport,
      i: handlers.onToggleStatistics,
      o: handlers.onBrowse,
    };
    const handler = letterHandlers[event.key.toLowerCase()];
    if (handler === undefined) return;
    event.preventDefault();
    handler();
  });

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => handleKeyDown(event);
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);
}
