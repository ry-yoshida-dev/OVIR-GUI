import type { ReactElement } from "react";
import { Picture } from "./Picture";

interface ModelKeyProps {
  readonly isCompared: boolean;
  readonly isLine: boolean;
}

/** Legend key of the shown or compared model, as a line or a tag swatch. */
export function ModelKey({ isCompared, isLine }: ModelKeyProps): ReactElement {
  return (
    <Picture width={20} height={10} isBare>
      {isLine ? (
        <line className={`car-picture-key-line${isCompared ? " compared" : ""}`} x1={1} y1={5} x2={19} y2={5} />
      ) : (
        <rect className={`car-picture-tag${isCompared ? " compared" : ""}`} x={1} y={1} width={18} height={8} />
      )}
    </Picture>
  );
}
