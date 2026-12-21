import { type ReactElement, type RefObject, useMemo, useState } from "react";
import { useDismiss } from "@/behaviors/useDismiss";
import { usePanelBeside } from "@/behaviors/usePanelBeside";
import {
  conditionText,
  facetFindingsOf,
  facetValueCountOf,
  facetValuesOf,
  numbersOf,
  rangeDomainOf,
  valueSharesOf,
} from "@/domain/columnFacets";
import { type ClassColors, classColorOf, SWATCH_FALLBACK_COLOR } from "@/domain/frameView";
import {
  type ColumnCondition,
  type ColumnDefinition,
  type ColumnKey,
  type TableFilter,
  type TableRow,
} from "@/domain/resultTable";
import { UNIT_RANGE } from "@/domain/scoreHistogram";
import { RangeFacet } from "./RangeFacet";
import { ValueFacet } from "./ValueFacet";

interface FilterPanelProps {
  readonly columns: readonly ColumnDefinition[];
  readonly rows: readonly TableRow[];
  readonly filter: TableFilter;
  readonly initialKey: ColumnKey;
  readonly anchor: RefObject<HTMLElement | null>;
  readonly listedCount: number;
  readonly totalCount: number;
  readonly classColors: ClassColors;
  readonly onConditionChange: (key: ColumnKey, condition: ColumnCondition | undefined) => void;
  readonly onClear: () => void;
  readonly onClose: () => void;
}

/**
 * Floating panel listing every filterable column with its current condition beside the breakdown of the chosen one;
 * every change applies to the table at once.
 */
export function FilterPanel({
  columns,
  rows,
  filter,
  initialKey,
  anchor,
  listedCount,
  totalCount,
  classColors,
  onConditionChange,
  onClear,
  onClose,
}: FilterPanelProps): ReactElement | null {
  const { panel, position, isPlaced } = usePanelBeside<HTMLDivElement>(anchor, "left");
  const classNames = useMemo(() => Object.keys(classColors), [classColors]);
  const [detail, setDetail] = useState<HTMLElement | null>(null);
  const [selectedKey, setSelectedKey] = useState(initialKey);
  useDismiss([panel, anchor], onClose);

  const column = columns.find((candidate) => candidate.key === selectedKey) ?? columns[0];
  const findings = useMemo(
    () => (column === undefined ? [] : facetFindingsOf(rows, filter, column.key)),
    [rows, filter, column],
  );
  const shares = useMemo(
    () => (column?.kind === "values"
        ? valueSharesOf(facetValuesOf(rows, column.key, column.key === "class" ? classNames : []), findings, column.key)
        : []),
    [rows, findings, column, classNames],
  );
  const valueCounts = useMemo(
    () =>
      new Map(
        columns
          .filter((candidate) => candidate.kind === "values")
          .map((candidate) => [
            candidate.key,
            facetValueCountOf(rows, candidate.key, candidate.key === "class" ? classNames : []),
          ]),
      ),
    [rows, columns, classNames],
  );
  const numbers = useMemo(
    () => (column?.kind === "range" ? numbersOf(findings, column.key) : []),
    [findings, column],
  );
  const domain = useMemo(
    () => (column?.kind === "range" ? rangeDomainOf(rows, column.key) : UNIT_RANGE),
    [rows, column],
  );
  if (column === undefined) return null;
  const condition = filter[column.key];

  return (
    <div
      ref={panel}
      className="filter-panel"
      style={isPlaced ? position : { ...position, visibility: "hidden" }}
    >
      <div className="filter-panel-rail">
        <div className="filter-panel-tally">
          <b>{listedCount}</b> of {totalCount} listed
        </div>
        {columns.map((candidate) => {
          const candidateCondition = filter[candidate.key];
          return (
            <button
              key={candidate.key}
              className={`filter-panel-item${candidate.key === column.key ? " selected" : ""}${candidateCondition === undefined ? "" : " filtered"}`}
              onClick={() => setSelectedKey(candidate.key)}
            >
              <span className="filter-panel-item-label">{candidate.label}</span>
              <span className="filter-panel-item-state">
                {conditionText(
                  candidateCondition,
                  valueCounts.get(candidate.key) ?? 0,
                  candidate.key,
                )}
              </span>
            </button>
          );
        })}
        <span className="grow" />
        <button className="ghost small filter-panel-clear" disabled={Object.keys(filter).length === 0} onClick={onClear}>
          Clear all
        </button>
      </div>
      <div ref={setDetail} className="filter-panel-detail">
        {column.kind === "values" ? (
          <ValueFacet
            key={column.key}
            column={column}
            shares={shares}
            condition={condition}
            colorOf={
              column.key === "class"
                ? (className) => classColorOf(classColors, className, SWATCH_FALLBACK_COLOR)
                : null
            }
            onChange={(next) => onConditionChange(column.key, next)}
            scroller={detail}
          />
        ) : (
          <RangeFacet
            key={column.key}
            column={column}
            numbers={numbers}
            domain={domain}
            condition={condition}
            onChange={(next) => onConditionChange(column.key, next)}
          />
        )}
      </div>
    </div>
  );
}
