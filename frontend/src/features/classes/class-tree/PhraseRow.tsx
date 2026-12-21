import type { DragEvent, ReactNode } from "react";
import { PromptKindTile } from "./PromptKindTile";
import { treeItemAttributes } from "./classTreeModel";

interface PhraseRowProps {
  readonly phrase: string;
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
      {...treeItemAttributes(2, isSelected)}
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
