import type { ReactNode } from "react";
export interface LegendEntry {
  readonly key: string;
  readonly label: string;
  readonly color: string;
  readonly isLine?: boolean;
}

interface ChartLegendProps {
  readonly entries: readonly LegendEntry[];
}

/**
 * Row of swatches naming the series of a chart.
 */
export function ChartLegend({ entries }: ChartLegendProps): ReactNode {
  return (
    <div className="chart-key">
      {entries.map((entry) => (
        <span key={entry.key} className="chart-key-entry">
          <span
            className={entry.isLine === true ? "chart-key-line" : "chart-key-swatch"}
            style={{ background: entry.color }}
          />
          {entry.label}
        </span>
      ))}
    </div>
  );
}
