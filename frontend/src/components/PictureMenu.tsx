import { type KeyboardEvent, type ReactElement, type ReactNode, useEffect, useId, useState } from "react";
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

export interface PictureMenuProps<T extends string> {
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
}

const MENU_MARGINS = { near: 4, far: 4 };
const MENU_GAP = 2;
const EXTRA_COLUMN_WIDTH = "56px";

function gridColumnsOf(columns: readonly string[]): string {
  return ["minmax(0, 1fr)", "auto", ...columns.map(() => EXTRA_COLUMN_WIDTH)].join(" ");
}

/**
 * List opened under a picture field, naming and picturing each option; the arrow keys move through the available ones.
 */
export function PictureMenu<T extends string>({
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
}: PictureMenuProps<T>): ReactElement {
  const id = useId();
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
      aria-activedescendant={options[activeIndex] === undefined ? undefined : `${id}-${activeIndex}`}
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
          id={`${id}-${index}`}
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

