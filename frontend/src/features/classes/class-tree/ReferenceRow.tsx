import type { DragEvent, ReactNode } from "react";
import { api } from "@/api/client";
import type { ReferenceEntry } from "@/api/types";
import { countedNoun } from "@/domain/statisticsFormat";
import { treeItemAttributes, type TreePlace } from "./classTreeModel";

interface ReferenceRowProps {
  readonly reference: ReferenceEntry;
  readonly place: TreePlace;
  readonly isSelected: boolean;
  readonly isImagePromptSupported: boolean;
  readonly onSelect: () => void;
  readonly onDragStart: (event: DragEvent) => void;
  readonly onDragEnd: () => void;
  readonly onDragOver: (event: DragEvent) => void;
}

export function ReferenceRow({
  reference,
  place,
  isSelected,
  isImagePromptSupported,
  onSelect,
  onDragStart,
  onDragEnd,
  onDragOver,
}: ReferenceRowProps): ReactNode {
  return (
    <div
      {...treeItemAttributes(2, isSelected, place)}
      className={["tree-row child", isSelected ? "selected" : "", isImagePromptSupported ? "" : "disabled"].join(" ")}
      title={
        isImagePromptSupported
          ? `${countedNoun(reference.boxes.length, "box", "boxes")} on ${reference.name}`
          : "The selected model does not take image prompts"
      }
      draggable
      onDragStart={onDragStart}
      onDragEnd={onDragEnd}
      onDragOver={onDragOver}
      onClick={onSelect}
    >
      <img className="thumb" src={api.referenceImageUrl(reference.name, reference.digest)} alt="" />
      <span className="label">{reference.name}</span>
      <span className="faint small">
        {countedNoun(reference.boxes.length, "box", "boxes")}
      </span>
    </div>
  );
}
