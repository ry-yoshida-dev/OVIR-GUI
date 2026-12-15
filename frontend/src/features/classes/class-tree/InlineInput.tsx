import { useRef } from "react";
import { useEditableText } from "@/behaviors/useEditableText";

interface InlineInputProps {
  readonly initialValue: string;
  readonly placeholder: string;
  readonly onCommit: (value: string) => Promise<boolean>;
  readonly onCancel: () => void;
}

/**
 * Field editing a name in place: Enter or leaving the field commits it, Escape cancels.
 */
export function InlineInput({ initialValue, placeholder, onCommit, onCancel }: InlineInputProps) {
  const { text, setText } = useEditableText(initialValue);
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
    <input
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
        if (event.key === "Enter") void commit();
        if (event.key === "Escape") cancel();
      }}
      onBlur={() => void commit()}
    />
  );
}
