import type { DragEvent, ReactNode } from "react";
import { PromptKindTile } from "./PromptKindTile";
import { treeItemAttributes, type TreePlace } from "./classTreeModel";

interface PhraseRowProps {
  readonly phrase: string;
  readonly place: TreePlace;
  readonly isSelected: boolean;
  readonly isDropBefore: boolean;
  readonly isDraggable: boolean;
  readonly renameInput: ReactNode | null;
  readonly onSelect: () => void;
  readonly onRename: () => void;
  readonly onDragStart: (event: DragEvent) => void;
  readonly onDragEnd: () => void;
  readonly onDragOver: (event: DragEvent) => void;
}

export function PhraseRow({
  phrase,
  place,
  isSelected,
  isDropBefore,
  isDraggable,
  renameInput,
  onSelect,
  onRename,
  onDragStart,
  onDragEnd,
  onDragOver,
}: PhraseRowProps): ReactNode {
  return (
    <div
      {...treeItemAttributes(2, isSelected, place)}
      className={["tree-row child", isSelected ? "selected" : "", isDropBefore ? "drop-before" : ""].join(" ")}
      draggable={isDraggable}
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      onDragOver={onDragOver}
      onClick={onSelect}
      onDoubleClick={onRename}
    >
      <PromptKindTile kind="text" />
      {renameInput ?? <span className="label">{phrase}</span>}
    </div>
  );
}
