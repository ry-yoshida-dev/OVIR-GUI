import type { ReactNode } from "react";
import { countTicksOf } from "@/domain/countTicks";
import { formatCount } from "@/domain/statisticsFormat";

export interface ChartColumn {
  readonly key: string;
  readonly label: string;
  readonly value: number;
  readonly title: string;
  readonly isMuted?: boolean;
}

interface ColumnChartProps {
  readonly columns: readonly ChartColumn[];
  readonly color: string;
  readonly height?: number;
  readonly isValueShown?: boolean;
  readonly axisLabel?: string;
}

const TICK_TARGET_COUNT = 3;

/**
 * Counts as columns rising from one baseline, with hairline gridlines at round values, the value on each cap when
 * there is room, and the exact count of every column when hovered.
 */
export function ColumnChart({ columns, color, height = 120, isValueShown = false, axisLabel }: ColumnChartProps): ReactNode {
  const ticks = countTicksOf(Math.max(0, ...columns.map((column) => column.value)), TICK_TARGET_COUNT);
  const top = ticks[ticks.length - 1] ?? 1;
  return (
    <div className="column-chart">
      <div className="column-chart-body" style={{ height }}>
        <div className="column-chart-axis">
          {ticks.map((tick) => (
            <span key={tick} style={{ bottom: `${(tick / top) * 100}%` }}>
              {formatCount(tick)}
            </span>
          ))}
        </div>
        <div className="column-chart-plot">
          {ticks.map((tick) => (
            <div
              key={tick}
              className={`column-chart-grid${tick === 0 ? " baseline" : ""}`}
              style={{ bottom: `${(tick / top) * 100}%` }}
            />
          ))}
          {columns.map((column) => (
            <div key={column.key} className="column-chart-slot" title={column.title}>
              {isValueShown && column.value > 0 && (
                <span className="column-chart-value" style={{ bottom: `${(column.value / top) * 100}%` }}>
                  {formatCount(column.value)}
                </span>
              )}
              <div
                className={`column-chart-bar${column.isMuted === true ? " muted" : ""}`}
                style={{ height: `${(column.value / top) * 100}%`, background: color }}
              />
            </div>
          ))}
        </div>
      </div>
      <div className="column-chart-labels">
        {columns.map((column) => (
          <span key={column.key}>{column.label}</span>
        ))}
      </div>
      {axisLabel !== undefined && <div className="column-chart-axis-label">{axisLabel}</div>}
    </div>
  );
}
