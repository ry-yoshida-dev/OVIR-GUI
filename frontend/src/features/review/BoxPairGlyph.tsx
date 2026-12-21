import type { ReactElement } from "react";

const PAIR_WIDTH = 26;
const PAIR_HEIGHT = 14;

interface BoxPairGlyphProps {
  readonly isDuplicate: boolean;
}

/**
 * Two boxes of one class: apart enough to both stay, or so overlapped that the lower-scored one goes.
 */
export function BoxPairGlyph({ isDuplicate }: BoxPairGlyphProps): ReactElement {
  return (
    <svg
      className="box-pair-glyph"
      width={PAIR_WIDTH}
      height={PAIR_HEIGHT}
      viewBox={`0 0 ${PAIR_WIDTH} ${PAIR_HEIGHT}`}
      aria-hidden="true"
    >
      {isDuplicate ? (
        <>
          <rect className="removed" x={8} y={3} width={13} height={10} />
          <rect className="kept" x={3} y={1} width={13} height={10} />
        </>
      ) : (
        <>
          <rect className="kept" x={1} y={1} width={13} height={10} />
          <rect className="kept" x={12} y={3} width={13} height={10} />
        </>
      )}
    </svg>
  );
}
