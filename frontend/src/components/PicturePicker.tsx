import { type KeyboardEvent, type ReactNode, useEffect, useState } from "react";
import { useDismiss } from "@/behaviors/useDismiss";
import { useViewportPosition } from "@/behaviors/useViewportPosition";
import "./PicturePicker.css";

export interface PictureOption<T extends string> {
  readonly value: T;
  readonly title: string;
  /** Picture beside the name; a list with one preview for all options leaves it out. */
  readonly picture?: ReactNode;
  readonly isAvailable: boolean;
  /** Shown under the name of an option that cannot be chosen, instead of saying the model does not offer it. */
  readonly note?: string;
  /** Cells under the extra columns of the picker, in their order. */
  readonly cells?: readonly ReactNode[];
}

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

const MENU_MARGINS = { near: 4, far: 4 };
const MENU_GAP = 2;
const EXTRA_COLUMN_WIDTH = "56px";

function gridColumnsOf(columns: readonly string[]): string {
  return ["minmax(0, 1fr)", "auto", ...columns.map(() => EXTRA_COLUMN_WIDTH)].join(" ");
}

function PictureMenu<T extends string>({
  anchor,
  label,
  options,
  isChosen,
  isMultiple,
  description,
  preview,
  columns,
  unavailableTitle,
  onChoose,
  onClose,
}: {
  readonly anchor: HTMLElement;
  readonly label: string;
  readonly options: readonly PictureOption<T>[];
  readonly isChosen: (option: PictureOption<T>) => boolean;
  /** Whether several options can be chosen, each with a check box, the list staying open as they are switched. */
  readonly isMultiple: boolean;
  readonly description: string | undefined;
  /** One picture above the options showing the option pointed at, or the active one when none is. */
  readonly preview: ((value: T) => ReactNode) | undefined;
  readonly columns: readonly string[];
  readonly unavailableTitle: string | undefined;
  readonly onChoose: (value: T) => void;
  readonly onClose: () => void;
}) {
  const bounds = anchor.getBoundingClientRect();
  const { element, position } = useViewportPosition<HTMLDivElement>(bounds.left, bounds.bottom + MENU_GAP, MENU_MARGINS);
  const [activeIndex, setActiveIndex] = useState(() =>
    Math.max(0, options.findIndex((option) => option.isAvailable && isChosen(option))),
  );
  const [pointedIndex, setPointedIndex] = useState<number | null>(null);
  const previewed = options[pointedIndex ?? activeIndex];
  useDismiss([element, { current: anchor }], onClose);
  useEffect(() => element.current?.focus(), [element]);
  const gridTemplateColumns = gridColumnsOf(columns);

  const step = (direction: 1 | -1) => {
    const count = options.length;
    for (let offset = 1; offset <= count; offset += 1) {
      const index = (activeIndex + direction * offset + count * offset) % count;
      if (options[index]?.isAvailable) {
        setActiveIndex(index);
        return;
      }
    }
  };
  const choose = (option: PictureOption<T> | undefined) => {
    if (option !== undefined && option.isAvailable) onChoose(option.value);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    setPointedIndex(null);
    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        step(1);
        break;
      case "ArrowUp":
        event.preventDefault();
        step(-1);
        break;
      case "Enter":
      case " ":
        event.preventDefault();
        choose(options[activeIndex]);
        break;
      case "Escape":
        event.preventDefault();
        onClose();
        anchor.focus();
        break;
    }
  };

  return (
    <div
      ref={element}
      className="menu picture-menu"
      role="listbox"
      aria-label={label}
      aria-multiselectable={isMultiple}
      tabIndex={-1}
      style={{ ...position, minWidth: bounds.width }}
      onKeyDown={onKeyDown}
      onMouseLeave={() => setPointedIndex(null)}
    >
      <div className="picture-menu-row picture-menu-heading" style={{ gridTemplateColumns }} aria-hidden>
        <span>{label}</span>
        <span />
        {columns.map((column) => (
          <span key={column} className="picture-menu-cell">
            {column}
          </span>
        ))}
      </div>
      {description !== undefined && <p className="picture-menu-description">{description}</p>}
      {preview !== undefined && previewed !== undefined && (
        <div className="picture-menu-preview">{preview(previewed.value)}</div>
      )}
      {options.map((option, index) => (
        <div
          key={option.value}
          role="option"
          aria-selected={isChosen(option)}
          aria-disabled={!option.isAvailable}
          className={`picture-menu-row picture-menu-option${index === activeIndex ? " active" : ""}${option.isAvailable ? "" : " unavailable"}`}
          style={{ gridTemplateColumns }}
          title={option.isAvailable ? undefined : unavailableTitle}
          onMouseEnter={() => {
            setPointedIndex(index);
            if (option.isAvailable) setActiveIndex(index);
          }}
          onClick={() => choose(option)}
        >
          <span className="picture-menu-name">
            <span className="picture-menu-title">
              {isMultiple && (
                <span className={`picture-menu-check${isChosen(option) ? " checked" : ""}`} aria-hidden>
                  {isChosen(option) ? "✓" : ""}
                </span>
              )}
              {option.title}
            </span>
            {!option.isAvailable && <span className="picture-menu-note">{option.note ?? "Not with this model"}</span>}
          </span>
          {option.picture}
          {option.cells?.map((cell, cellIndex) => (
            <span key={columns[cellIndex] ?? cellIndex} className="picture-menu-cell">
              {cell}
            </span>
          ))}
        </div>
      ))}
    </div>
  );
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
}: PicturePickerProps<T>) {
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
}: PictureChecklistProps<T>) {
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
