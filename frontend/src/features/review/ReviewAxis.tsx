import type { ReactElement, ReactNode } from "react";

interface ReviewAxisProps {
  readonly lower: ReactNode;
  readonly upper: ReactNode;
  readonly isDisabled?: boolean;
}

/**
 * Says under the charts what happens to what the bars count on either side of the line.
 */
export function ReviewAxis({ lower, upper, isDisabled = false }: ReviewAxisProps): ReactElement {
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
