import { type ReactElement, type ReactNode, useState } from "react";
import { type PictureOption, PictureMenu } from "./PictureMenu";
import "./PicturePicker.css";

interface PictureChecklistProps<T extends string> {
  /** Name of the choice, heading the list and naming the field for assistive technology. */
  readonly label: string;
  /** What the choice is for, in a line or two under the heading of the list. */
  readonly description?: string;
  /** One picture above the options for the option pointed at, in place of a picture on every option. */
  readonly preview?: (value: T) => ReactNode;
  /** Options in the order the chosen values are passed on; an unavailable one stays as it is, checked or not. */
  readonly options: readonly PictureOption<T>[];
  readonly chosen: readonly T[];
  /** Text of the field, summing up what is chosen. */
  readonly summary: string;
  readonly isDisabled: boolean;
  readonly title: string;
  readonly onChange: (chosen: readonly T[]) => void;
}

/**
 * One-line field summing up the chosen options, opening a list that names and pictures each option with a check box;
 * the list stays open while options are switched on and off.
 */
export function PictureChecklist<T extends string>({
  label,
  description,
  preview,
  options,
  chosen,
  summary,
  isDisabled,
  title,
  onChange,
}: PictureChecklistProps<T>): ReactElement {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const close = () => setAnchor(null);
  const toggle = (value: T) => {
    const isOn = !chosen.includes(value);
    onChange(
      options
        .map((option) => option.value)
        .filter((optionValue) => (optionValue === value ? isOn : chosen.includes(optionValue))),
    );
  };

  return (
    <>
      <button
        type="button"
        className={`picture-picker${anchor === null ? "" : " open"}`}
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={anchor !== null}
        disabled={isDisabled}
        title={title}
        onClick={(event) => (anchor === null ? setAnchor(event.currentTarget) : close())}
      >
        <span className="picture-picker-name">{summary}</span>
        <span className="picture-picker-chevron" aria-hidden>
          ▾
        </span>
      </button>
      {anchor !== null && (
        <PictureMenu
          anchor={anchor}
          label={label}
          options={options}
          isChosen={(option) => chosen.includes(option.value)}
          isMultiple
          description={description}
          preview={preview}
          columns={[]}
          unavailableTitle={undefined}
          onChoose={toggle}
          onClose={close}
        />
      )}
    </>
  );
}
