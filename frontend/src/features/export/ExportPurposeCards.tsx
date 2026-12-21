import type { ReactElement, ReactNode } from "react";
import type { ExportPurposeValue } from "@/api/types";
import { AnnotationsGlyph } from "@/components/glyphs/AnnotationsGlyph";
import { ClassFoldersGlyph } from "@/components/glyphs/ClassFoldersGlyph";
import { CropGlyph } from "@/components/glyphs/CropGlyph";

interface ExportPurposeCardsProps {
  readonly purposes: readonly { readonly value: ExportPurposeValue; readonly label: string; readonly description: string }[];
  readonly selected: ExportPurposeValue;
  readonly onSelect: (purpose: ExportPurposeValue) => void;
}

const PURPOSE_GLYPHS: Record<ExportPurposeValue, ReactNode> = {
  annotations: <AnnotationsGlyph />,
  crops: <CropGlyph />,
  class_folders: <ClassFoldersGlyph />,
};

/**
 * Cards choosing what an export gives: files listing the findings, cropped objects or class folders.
 */
export function ExportPurposeCards({ purposes, selected, onSelect }: ExportPurposeCardsProps): ReactElement {
  return (
    <div className="export-purposes" role="radiogroup" aria-label="What to export">
      {purposes.map((purpose) => (
        <button
          key={purpose.value}
          type="button"
          role="radio"
          aria-checked={purpose.value === selected}
          className={`export-purpose${purpose.value === selected ? " active" : ""}`}
          onClick={() => onSelect(purpose.value)}
        >
          {PURPOSE_GLYPHS[purpose.value]}
          <span className="export-purpose-text">
            <span className="export-purpose-title">{purpose.label}</span>
            <span className="export-purpose-description">{purpose.description}</span>
          </span>
        </button>
      ))}
    </div>
  );
}
