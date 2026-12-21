import { type ReactElement, type ReactNode, useState } from "react";
import { type PictureOption, PictureMenu } from "./PictureMenu";
import "./PicturePicker.css";

interface PicturePickerProps<T extends string> {
  /** Name of the choice, heading the list and naming the field for assistive technology. */
  readonly label: string;
  /** What the choice is for, in a line or two under the heading of the list. */
  readonly description?: string;
  /** One picture above the options for the option pointed at, in place of a picture on every option. */
  readonly preview?: (value: T) => ReactNode;
  readonly options: readonly PictureOption<T>[];
  readonly chosen: T;
  readonly isDisabled: boolean;
  readonly title: string;
  /** Tooltip of options that cannot be chosen. */
  readonly unavailableTitle?: string;
  /** Headings of columns after the names, such as which choices use the prompts. */
  readonly columns?: readonly string[];
  readonly onChoose: (value: T) => void;
}

/**
 * One-line field showing the chosen option, opening a list that names and pictures each option. Options that cannot be chosen
 * stay listed but disabled.
 */
export function PicturePicker<T extends string>({
  label,
  description,
  preview,
  options,
  chosen,
  isDisabled,
  title,
  unavailableTitle,
  columns = [],
  onChoose,
}: PicturePickerProps<T>): ReactElement {
  const [anchor, setAnchor] = useState<HTMLElement | null>(null);
  const chosenTitle = options.find((option) => option.value === chosen)?.title ?? chosen;
  const close = () => setAnchor(null);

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
        <span className="picture-picker-name">{chosenTitle}</span>
        <span className="picture-picker-chevron" aria-hidden>
          ▾
        </span>
      </button>
      {anchor !== null && (
        <PictureMenu
          anchor={anchor}
          label={label}
          options={options}
          isChosen={(option) => option.value === chosen}
          isMultiple={false}
          description={description}
          preview={preview}
          columns={columns}
          unavailableTitle={unavailableTitle}
          onChoose={(value) => {
            close();
            anchor.focus();
            if (value !== chosen) onChoose(value);
          }}
          onClose={close}
        />
      )}
    </>
  );
}

