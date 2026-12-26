import { memo, type MouseEvent, type ReactElement } from "react";
import type { MediaEntry } from "@/api/types";
import { isDeepEqual } from "@/domain/deepEquality";
import { countedNoun } from "@/domain/statisticsFormat";
import { MediaStatusMark } from "./MediaStatusMark";
import { MediaStatusNote } from "./MediaStatusNote";

interface MediaListRowProps {
  readonly entry: MediaEntry;
  readonly height: number;
  readonly isCurrent: boolean;
  readonly isChecked: boolean;
  readonly isInferring: boolean;
  readonly onSelect: (path: string) => void;
  readonly onCheck: (path: string, isChecked: boolean) => void;
  readonly onOpenMenu: (event: MouseEvent, path: string) => void;
}

/**
 * One file of the media list. It renders again only when the file or its marks change, since every answer of the server
 * brings thousands of new but equal entries.
 */
export const MediaListRow = memo(
  function MediaListRow({
    entry,
    height,
    isCurrent,
    isChecked,
    isInferring,
    onSelect,
    onCheck,
    onOpenMenu,
  }: MediaListRowProps): ReactElement {
    return (
      <div
        data-path={entry.path}
        className={`list-item${isCurrent ? " current" : ""}${isChecked && !isCurrent ? " selected" : ""}`}
        style={{ height }}
        title={`${entry.path}\n${entry.description}${entry.frame_count === null ? "" : `\n${countedNoun(entry.frame_count, "frame")} at ${entry.fps?.toFixed(2)} fps`}`}
        onClick={() => onSelect(entry.path)}
        onContextMenu={(event) => onOpenMenu(event, entry.path)}
      >
        <input
          type="checkbox"
          checked={isChecked}
          aria-label={`Check ${entry.name}`}
          onClick={(event) => event.stopPropagation()}
          onChange={(event) => onCheck(entry.path, event.target.checked)}
        />
        <MediaStatusMark entry={entry} isInferring={isInferring} />
        <span className="name">{entry.name}</span>
        <MediaStatusNote entry={entry} isInferring={isInferring} />
      </div>
    );
  },
  (previous, next) =>
    previous.height === next.height &&
    previous.isCurrent === next.isCurrent &&
    previous.isChecked === next.isChecked &&
    previous.isInferring === next.isInferring &&
    previous.onSelect === next.onSelect &&
    previous.onCheck === next.onCheck &&
    previous.onOpenMenu === next.onOpenMenu &&
    isDeepEqual(previous.entry, next.entry),
);
