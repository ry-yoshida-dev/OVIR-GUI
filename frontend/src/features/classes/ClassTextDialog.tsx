import { type ReactNode, useState } from "react";
import { api, errorMessage } from "@/api/client";
import type { ClassEntry } from "@/api/types";
import { isConvertingText } from "@/behaviors/textConversion";
import { Dialog } from "@/components/Dialog";
import { useDiscardConfirmation } from "@/components/useDiscardConfirmation";

interface ClassTextDialogProps {
  readonly classes: readonly ClassEntry[];
  readonly onClose: () => void;
}

function textOf(entry: ClassEntry): string {
  if (entry.phrases.length === 1 && entry.phrases[0] === entry.name) return entry.name;
  return `${entry.name}: ${entry.phrases.join(", ")}`.trimEnd();
}

export function ClassTextDialog({ classes, onClose }: ClassTextDialogProps): ReactNode {
  const [initialText] = useState(() => classes.map(textOf).join("\n"));
  const [text, setText] = useState(initialText);
  const [error, setError] = useState("");
  const closeAsking = useDiscardConfirmation(
    text === initialText
      ? null
      : { title: "Discard Changes", message: "The edited classes are not applied yet. Discard the changes?" },
    onClose,
  );
  const apply = async () => {
    try {
      await api.replaceClassesText(text);
      onClose();
    } catch (caught) {
      setError(errorMessage(caught));
    }
  };
  return (
    <Dialog
      title="Edit Classes as Text"
      onClose={closeAsking}
      width={560}
      footer={
        <>
          <button onClick={onClose}>Cancel</button>
          <button className="primary" onClick={() => void apply()}>
            Apply
          </button>
        </>
      }
    >
      <div className="hint">
        One class per line: <span className="snippet">person</span> or <span className="snippet">car: car, suv, taxi</span>.
        Reference images stay with the classes that keep their name.
      </div>
      <textarea
        className="mono"
        rows={16}
        value={text}
        autoFocus
        spellCheck={false}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => {
          if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey) || isConvertingText(event)) return;
          event.preventDefault();
          void apply();
        }}
      />
      {error !== "" && <div className="error-text">{error}</div>}
    </Dialog>
  );
}
