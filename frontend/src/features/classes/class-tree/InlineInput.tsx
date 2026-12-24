import { type ReactNode, useRef, useState, useSyncExternalStore } from "react";
import { shownError, subscribeToErrors } from "@/behaviors/errorReports";
import { isConvertingText } from "@/behaviors/textConversion";
import { useEditableText } from "@/behaviors/useEditableText";
import { INLINE_ERROR_ATTRIBUTE } from "@/components/ErrorLayer";

interface InlineInputProps {
  readonly initialValue: string;
  readonly placeholder: string;
  readonly onCommit: (value: string) => Promise<boolean>;
  readonly onCancel: () => void;
}

/**
 * Field editing a name in place: Enter or leaving the field commits it, Escape cancels. A refused name keeps the field
 * open with the reason on a line of its own below, starting under the field.
 */
export function InlineInput({ initialValue, placeholder, onCommit, onCancel }: InlineInputProps): ReactNode {
  const { text, setText } = useEditableText(initialValue);
  const [field, setField] = useState<HTMLInputElement | null>(null);
  const error = useSyncExternalStore(subscribeToErrors, shownError);
  const message =
    error !== null && error.origin.kind === "control" && error.origin.element === field ? error.message : null;
  // The reason starts under the field: its row runs on to a line of its own, indented by where the field begins.
  const indentUnderField = (note: HTMLDivElement | null) => {
    const row = note?.parentElement;
    if (note == null || field === null || row == null) return;
    const rowStart = row.getBoundingClientRect().left + parseFloat(getComputedStyle(row).paddingLeft);
    note.style.paddingLeft = `${field.getBoundingClientRect().left - rowStart}px`;
  };
  // Set while committing and once cancelled: moving the focus away then blurs the field, which must not commit.
  const isClosed = useRef(false);
  const cancel = () => {
    isClosed.current = true;
    onCancel();
  };
  const commit = async () => {
    if (isClosed.current) return;
    if (text.trim() === "" || text === initialValue) {
      cancel();
      return;
    }
    isClosed.current = true;
    isClosed.current = await onCommit(text);
  };
  return (
    <>
      <input
        ref={setField}
        {...{ [INLINE_ERROR_ATTRIBUTE]: "" }}
        type="text"
        autoFocus
        value={text}
        placeholder={placeholder}
        aria-label={placeholder}
        onChange={(event) => setText(event.target.value)}
        onClick={(event) => event.stopPropagation()}
        onDoubleClick={(event) => event.stopPropagation()}
        onKeyDown={(event) => {
          event.stopPropagation();
          if (isConvertingText(event)) return;
          if (event.key === "Enter") void commit();
          if (event.key === "Escape") cancel();
        }}
        onBlur={() => void commit()}
      />
      {message !== null && (
        <div ref={indentUnderField} className="field-error" role="alert">
          {message}
        </div>
      )}
    </>
  );
}
