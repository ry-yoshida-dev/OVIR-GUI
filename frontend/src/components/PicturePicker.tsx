import { type KeyboardEvent, type ReactNode, useEffect, useState } from "react";
import { useDismiss } from "@/behaviors/useDismiss";
import { useViewportPosition } from "@/behaviors/useViewportPosition";

export interface PictureOption<T extends string> {
  readonly value: T;
  readonly title: string;
  readonly picture: ReactNode;
  readonly isAvailable: boolean;
  /** Cells under the extra columns of the picker, in their order. */
  readonly cells?: readonly ReactNode[];
}

interface PicturePickerProps<T extends string> {
  /** Name of the choice, heading the list and naming the field for assistive technology. */
  readonly label: string;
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
  chosen,
  columns,
  unavailableTitle,
  onChoose,
  onClose,
}: {
  readonly anchor: HTMLElement;
  readonly label: string;
  readonly options: readonly PictureOption<T>[];
  readonly chosen: T;
  readonly columns: readonly string[];
  readonly unavailableTitle: string | undefined;
  readonly onChoose: (value: T) => void;
  readonly onClose: () => void;
}) {
  const bounds = anchor.getBoundingClientRect();
  const { element, position } = useViewportPosition<HTMLDivElement>(bounds.left, bounds.bottom + MENU_GAP, MENU_MARGINS);
  const [activeIndex, setActiveIndex] = useState(() => options.findIndex((option) => option.value === chosen));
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
      tabIndex={-1}
      style={{ ...position, minWidth: bounds.width }}
      onKeyDown={onKeyDown}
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
      {options.map((option, index) => (
        <div
          key={option.value}
          role="option"
          aria-selected={option.value === chosen}
          aria-disabled={!option.isAvailable}
          className={`picture-menu-row picture-menu-option${index === activeIndex ? " active" : ""}${option.isAvailable ? "" : " unavailable"}`}
          style={{ gridTemplateColumns }}
          title={option.isAvailable ? undefined : unavailableTitle}
          onMouseEnter={() => option.isAvailable && setActiveIndex(index)}
          onClick={() => choose(option)}
        >
          <span className="picture-menu-name">
            {option.title}
            {!option.isAvailable && <span className="picture-menu-note">Not with this model</span>}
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
          chosen={chosen}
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
