import type { ReactNode } from "react";

interface ReviewAxisProps {
  readonly lower: ReactNode;
  readonly upper: ReactNode;
  readonly isDisabled?: boolean;
}

/**
 * Says under the charts what happens to what the bars count on either side of the line.
 */
export function ReviewAxis({ lower, upper, isDisabled = false }: ReviewAxisProps) {
  return (
    <div className={`score-chart-row review-axis${isDisabled ? " disabled" : ""}`}>
      <span />
      <div className="review-axis-ends">
        <span className="review-axis-end">← {lower}</span>
        <span className="review-axis-end">{upper} →</span>
      </div>
      <span />
      <span />
    </div>
  );
}

const PAIR_WIDTH = 26;
const PAIR_HEIGHT = 14;

/**
 * Two boxes of one class: apart enough to both stay, or so overlapped that the lower-scored one goes.
 */
export function BoxPairGlyph({ isDuplicate }: { readonly isDuplicate: boolean }) {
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
