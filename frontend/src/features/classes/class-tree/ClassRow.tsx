import type { DragEvent, ReactNode } from "react";
import type { ClassEntry } from "@/api/types";
import { countedNoun } from "@/domain/statisticsFormat";
import { type DropTarget, treeItemAttributes, type TreePlace } from "./classTreeModel";

interface ClassRowProps {
  readonly entry: ClassEntry;
  readonly classIndex: number;
  readonly isExpanded: boolean;
  readonly place: TreePlace;
  readonly isSelected: boolean;
  readonly isDropInto: boolean;
  readonly isDropBefore: boolean;
  readonly isDisabled: boolean;
  readonly renameInput: ReactNode | null;
  readonly onSelect: () => void;
  readonly onRename: () => void;
  readonly onToggleExpanded: () => void;
  readonly onDragOver: (event: DragEvent, target: DropTarget) => void;
}

/** Height of a class that is not being renamed, by which the rows out of view are placed. */
export const CLASS_ROW_HEIGHT = 26;

const BEFORE_CLASS_RATIO = 0.3;

/** Count of the noun, or nothing when there is none. */
function countedIfAny(count: number, noun: string): string {
  return count > 0 ? countedNoun(count, noun) : "";
}

function countsTextOf(entry: ClassEntry): string {
  return [
    entry.phrases.length === 1 && entry.phrases[0] === entry.name
      ? ""
      : countedNoun(entry.phrases.length, "prompt"),
    countedIfAny(entry.references.length, "image"),
    countedIfAny(entry.exemplar_count, "exemplar"),
    countedIfAny(entry.object_count, "object"),
  ]
    .filter((part) => part !== "")
    .join(" · ");
}

export function ClassRow({
  entry,
  classIndex,
  isExpanded,
  place,
  isSelected,
  isDropInto,
  isDropBefore,
  isDisabled,
  renameInput,
  onSelect,
  onRename,
  onToggleExpanded,
  onDragOver,
}: ClassRowProps): ReactNode {
  return (
    <div
      {...treeItemAttributes(1, isSelected, place)}
      aria-expanded={isExpanded}
      className={[
        "tree-row",
        isSelected ? "selected" : "",
        isDropInto ? "drop-into" : "",
        isDropBefore ? "drop-before" : "",
        isDisabled ? "disabled" : "",
      ].join(" ")}
      style={renameInput === null ? { height: CLASS_ROW_HEIGHT } : undefined}
      onClick={onSelect}
      onDoubleClick={onRename}
      onDragOver={(event) => {
        const bounds = event.currentTarget.getBoundingClientRect();
        const isUpper = event.clientY - bounds.top < bounds.height * BEFORE_CLASS_RATIO;
        onDragOver(event, isUpper ? { kind: "before-class", classIndex } : { kind: "into-class", classIndex });
      }}
    >
      <span
        className="toggle"
        aria-hidden="true"
        onClick={(event) => {
          event.stopPropagation();
          onToggleExpanded();
        }}
      >
        {isExpanded ? "▾" : "▸"}
      </span>
      <span className="swatch" style={{ background: entry.color }} />
      {renameInput ?? (
        <>
          <span className="label" title={entry.phrases.join(", ")}>
            {entry.name}
          </span>
          <span className="faint small">{countsTextOf(entry)}</span>
        </>
      )}
    </div>
  );
}
