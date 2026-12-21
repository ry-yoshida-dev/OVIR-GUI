import { type ReactElement, useEffect, useState } from "react";
import type { LabelPreview } from "@/api/types";
import { Dialog } from "@/components/Dialog";
import { AnnotationsGlyph } from "@/components/glyphs/AnnotationsGlyph";
import { ExpandGlyph } from "@/components/glyphs/ExpandGlyph";

interface LabelSnippetProps {
  readonly preview: LabelPreview | null;
  readonly isFailed: boolean;
}

type CopyOutcome = "copied" | "failed";

const OUTCOME_MILLISECONDS = 1500;

function copyLabelOf(outcome: CopyOutcome | null): string {
  switch (outcome) {
    case "copied":
      return "Copied";
    case "failed":
      return "Cannot copy";
    case null:
      return "Copy";
    default: {
      const unknown: never = outcome;
      throw new TypeError(`Unknown copy outcome: ${String(unknown)}`);
    }
  }
}

/**
 * Snippet of the label file the chosen export writes, named by its file, copyable and openable in a larger view.
 */
export function LabelSnippet({ preview, isFailed }: LabelSnippetProps): ReactElement {
  const [copyOutcome, setCopyOutcome] = useState<CopyOutcome | null>(null);
  const [isExpanded, setIsExpanded] = useState(false);
  useEffect(() => {
    if (copyOutcome === null) return;
    const timer = window.setTimeout(() => setCopyOutcome(null), OUTCOME_MILLISECONDS);
    return () => window.clearTimeout(timer);
  }, [copyOutcome]);
  const copy = async () => {
    try {
      // Refused in a page without permission to use the clipboard, such as an embedded one, and absent without HTTPS.
      await navigator.clipboard.writeText(preview?.text ?? "");
      setCopyOutcome("copied");
    } catch {
      setCopyOutcome("failed");
    }
  };

  const isEmpty = preview === null || preview.text === "";
  const title = preview === null || preview.file_name === "" ? "Written files" : preview.file_name;
  const notes = [
    ...(preview?.is_shown_picture_only ? ["shown picture"] : []),
    ...(preview?.is_truncated ? ["beginning only"] : []),
  ];
  const copyButton = (
    <button
      className="ghost small"
      disabled={isEmpty}
      onClick={() => void copy()}
      title={
        copyOutcome === "failed"
          ? "The browser does not let this page use the clipboard; select the text and copy it instead"
          : "Copy the label text"
      }
    >
      {copyLabelOf(copyOutcome)}
    </button>
  );

  return (
    <>
      <div className="label-snippet">
        <div className="label-snippet-header">
          <AnnotationsGlyph />
          <span className="label-snippet-title" title={title}>
            {preview === null ? "Label" : title}
          </span>
          {notes.length > 0 && <span className="muted">· {notes.join(" · ")}</span>}
          <span className="grow" />
          {copyButton}
          <button
            className="ghost icon"
            disabled={isEmpty}
            onClick={() => setIsExpanded(true)}
            title="Show the label in a larger view"
            aria-label="Expand the label"
          >
            <ExpandGlyph />
          </button>
        </div>
        {preview === null ? (
          <div className="label-snippet-body label-snippet-note">
            {isFailed ? "The label could not be created." : "Creating the label for the current selection…"}
          </div>
        ) : isEmpty ? (
          <div className="label-snippet-body label-snippet-note">No recognized pictures to export.</div>
        ) : (
          <pre className="label-snippet-body">{preview.text}</pre>
        )}
      </div>
      {isExpanded && preview !== null && (
        <Dialog
          title={<span className="label-snippet-title">{title}</span>}
          onClose={() => setIsExpanded(false)}
          width={760}
          footer={
            <>
              {notes.length > 0 && <span className="muted small left">{notes.join(" · ")}</span>}
              {copyButton}
              <button onClick={() => setIsExpanded(false)}>Close</button>
            </>
          }
        >
          <pre className="label-snippet label-snippet-expanded">{preview.text}</pre>
        </Dialog>
      )}
    </>
  );
}
