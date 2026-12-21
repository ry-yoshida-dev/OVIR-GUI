import { type ReactElement, useState } from "react";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import { percentText, type ValueShare } from "@/domain/columnFacets";
import type { ColumnCondition, ColumnDefinition } from "@/domain/resultTable";
import { withMembership } from "@/domain/sets";

interface ValueFacetProps {
  readonly column: ColumnDefinition;
  readonly shares: readonly ValueShare[];
  readonly condition: ColumnCondition | undefined;
  readonly colorOf: ((value: string) => string) | null;
  readonly onChange: (condition: ColumnCondition | undefined) => void;
  // Element scrolling the list, so that only the values in view are drawn.
  readonly scroller: HTMLElement | null;
}

const SEARCHED_VALUE_COUNT = 8;
const ROW_HEIGHT = 26;
const OVERSCAN = 10;
const BAR_COLOR = "var(--action-fill)";

/**
 * Checklist of a column's values, each with its share of the findings, whose changes apply at once.
 */
export function ValueFacet({ column, shares, condition, colorOf, onChange, scroller }: ValueFacetProps): ReactElement {
  const [search, setSearch] = useState("");
  const [list, setList] = useState<HTMLElement | null>(null);
  const checked = new Set(
    condition?.kind === "values" ? condition.values : shares.map((share) => share.value),
  );
  const shownShares = shares.filter((share) => share.value.toLowerCase().includes(search.toLowerCase()));
  const { first, last } = useVisibleRows(scroller, list, ROW_HEIGHT, shownShares.length, OVERSCAN);

  const setChecked = (value: string, isChecked: boolean) => {
    const next = withMembership(checked, value, isChecked);
    const isEveryChecked = shares.every((share) => next.has(share.value));
    onChange(isEveryChecked ? undefined : { kind: "values", values: [...next] });
  };

  return (
    <>
      <div className="filter-panel-detail-head">
        <span className="filter-panel-detail-title">{column.label}</span>
        <span className="grow" />
        <button className="ghost small" disabled={condition === undefined} onClick={() => onChange(undefined)}>
          Select all
        </button>
      </div>
      {shares.length > SEARCHED_VALUE_COUNT && (
        <input type="search" placeholder="Search" value={search} onChange={(event) => setSearch(event.target.value)} />
      )}
      <div
        ref={setList}
        className="filter-value-list"
        style={{ paddingTop: first * ROW_HEIGHT, paddingBottom: (shownShares.length - last) * ROW_HEIGHT }}
      >
        {shownShares.length === 0 && <div className="faint small">No values</div>}
        {shownShares.slice(first, last).map((share) => {
          const isChecked = checked.has(share.value);
          const color = colorOf?.(share.value) ?? BAR_COLOR;
          return (
            <label key={share.value} className={`filter-value-row${isChecked ? "" : " off"}`} style={{ height: ROW_HEIGHT }}>
              <input
                type="checkbox"
                checked={isChecked}
                onChange={(event) => setChecked(share.value, event.target.checked)}
              />
              <span className="filter-value-name" title={share.value}>
                {colorOf !== null && <span className="swatch inline-swatch" style={{ background: color }} />}
                {share.value}
              </span>
              <span className="filter-value-bar">
                <span style={{ width: `${share.share * 100}%`, background: color }} />
              </span>
              <span className="filter-value-share">{percentText(share.share)}</span>
            </label>
          );
        })}
      </div>
    </>
  );
}
