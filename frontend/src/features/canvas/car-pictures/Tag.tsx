import type { ReactElement } from "react";
import type { Look } from "./carShape";

const TAG_HEIGHT = 9;
const TAG_CHARACTER_WIDTH = 4.5;
const TAG_PADDING = 2.5;

interface TagProps extends Look {
  readonly text: string;
  readonly x?: number;
  readonly y?: number;
}

/** Label of a finding; draws nothing for empty text. */
export function Tag({ text, x = 9, y = 3, isCompared = false, opacity = 1 }: TagProps): ReactElement | null {
  if (text === "") return null;
  return (
    <g opacity={opacity}>
      <rect
        className={`car-picture-tag${isCompared ? " compared" : ""}`}
        x={x}
        y={y}
        width={text.length * TAG_CHARACTER_WIDTH + TAG_PADDING * 2}
        height={TAG_HEIGHT}
      />
      <text className="car-picture-tag-text" x={x + TAG_PADDING} y={y + TAG_HEIGHT - 2}>
        {text}
      </text>
    </g>
  );
}
