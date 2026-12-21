import type { ReactElement } from "react";
import { useEditableText } from "@/behaviors/useEditableText";
import { clamp } from "@/domain/numbers";

interface NumberFieldProps {
  readonly value: number;
  readonly onCommit: (value: number) => void;
  readonly minimum?: number;
  readonly maximum?: number;
  readonly step?: number;
  readonly isDisabled?: boolean;
  readonly width?: number;
  readonly title?: string;
}

export function NumberField({
  value,
  onCommit,
  minimum = 0,
  maximum = 1,
  step = 0.05,
  isDisabled = false,
  width,
  title,
}: NumberFieldProps): ReactElement {
  const { text, setText, reset } = useEditableText(String(value));
  const commit = () => {
    const parsed = Number.parseFloat(text);
    if (Number.isNaN(parsed)) {
      reset();
      return;
    }
    const clamped = clamp(parsed, minimum, maximum);
    setText(String(clamped));
    if (clamped !== value) onCommit(clamped);
  };
  return (
    <input
      type="number"
      value={text}
      min={minimum}
      max={maximum}
      step={step}
      disabled={isDisabled}
      title={title}
      style={{ width }}
      onChange={(event) => setText(event.target.value)}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === "Enter") commit();
      }}
    />
  );
}
