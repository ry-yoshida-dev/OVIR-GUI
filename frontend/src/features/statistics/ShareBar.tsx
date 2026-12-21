import type { ReactNode } from "react";
export interface ShareSegment {
  readonly key: string;
  readonly label: string;
  readonly value: number;
  readonly color: string;
}

interface ShareBarProps {
  readonly segments: readonly ShareSegment[];
  readonly total?: number;
  readonly height?: number;
}

/**
 * Horizontal bar split into segments by their share of the total, each naming its value when hovered; without a
 * total the segments fill the whole bar.
 */
export function ShareBar({ segments, total, height = 8 }: ShareBarProps): ReactNode {
  const sum = segments.reduce((running, segment) => running + segment.value, 0);
  const whole = Math.max(total ?? sum, 1);
  return (
    <div className="share-bar" style={{ height }}>
      {segments
        .filter((segment) => segment.value > 0)
        .map((segment) => (
          <div
            key={segment.key}
            className="share-bar-segment"
            style={{ flexBasis: `${(segment.value / whole) * 100}%`, background: segment.color }}
            title={`${segment.label}: ${segment.value.toLocaleString("en-US")}`}
          />
        ))}
    </div>
  );
}
