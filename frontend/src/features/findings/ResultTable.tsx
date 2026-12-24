import { type ReactElement, type ReactNode, useEffect, useEffectEvent, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { TaskValue } from "@/api/types";
import { onPressKeys } from "@/behaviors/pressKeys";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import { type ClassColors, classColorOf, SWATCH_FALLBACK_COLOR } from "@/domain/frameView";
import { type ColumnFonts, fittedColumnWidthsOf } from "@/domain/columnWidths";
import { clamp } from "@/domain/numbers";
import {
  type ColumnCondition,
  type ColumnDefinition,
  filterOfScope,
  type ColumnKey,
  columnsOf,
  cellTextOf,
  pictureKeyOf,
  type ResultScope,
  type SortOrder,
  type TableFilter,
  type TableRow,
} from "@/domain/resultTable";
import { PLAIN_TEMPLATE } from "@/domain/textTemplate";
import { scrollTopShowing } from "@/domain/visibleRows";
import { FilterPanel } from "./FilterPanel";
import { ExportGlyph } from "@/components/glyphs/ExportGlyph";
import { FilterGlyph } from "@/components/glyphs/FilterGlyph";
import { MediaKindGlyph } from "@/features/media/MediaKindGlyph";
import { MixedCheckbox } from "@/components/MixedCheckbox";
import { ResultsHeading } from "./ResultsHeading";
import { ScoreBars } from "./ScoreBars";
import { TemplateText } from "@/features/prompt-templates/TemplateText";
import { shortcutText } from "@/domain/shortcutText";
import "./Findings.css";

interface ResultTableProps {
  readonly task: TaskValue;
  readonly scope: ResultScope;
  readonly title: string;
  readonly emptyText: string;
  readonly isCollapsed: boolean;
  readonly onToggleCollapsed: () => void;
  readonly rows: readonly TableRow[];
  readonly allRows: readonly TableRow[];
  readonly filter: TableFilter;
  readonly onFilterChange: (filter: TableFilter) => void;
  readonly order: SortOrder | null;
  readonly onOrderChange: (order: SortOrder | null) => void;
  readonly currentPictureKey: string | null;
  readonly selectedKey: string | null;
  readonly onSelectRow: (row: TableRow) => void;
  readonly onSetAccepted: (rows: readonly TableRow[], isAccepted: boolean) => void;
  readonly classColors: ClassColors;
  readonly exportCount: number;
  /** Why the listed pictures cannot be exported now; null while they can. */
  readonly exportDisabledReason: string | null;
  /** Shown in place of the Export button while the images are exported. */
  readonly exportProgress: ReactNode;
  /** Download of the last export of these media; null while there is none. */
  readonly lastExportLink: ReactNode;
  readonly onExport: () => void;
}

const ROW_HEIGHT = 25;
const OVERSCAN = 12;
const HEADER_HEIGHT = 28;

interface SpacerRowProps {
  readonly rowCount: number;
  readonly columnCount: number;
}

function SpacerRow({ rowCount, columnCount }: SpacerRowProps): ReactElement {
  return (
    <tr style={{ height: rowCount * ROW_HEIGHT }}>
      <td colSpan={columnCount} className="spacer-cell" />
    </tr>
  );
}

export function ResultTable({
  task,
  scope,
  title,
  emptyText,
  isCollapsed,
  onToggleCollapsed,
  rows,
  allRows,
  filter,
  onFilterChange,
  order,
  onOrderChange,
  currentPictureKey,
  selectedKey,
  onSelectRow,
  onSetAccepted,
  classColors,
  exportCount,
  exportDisabledReason,
  exportProgress,
  lastExportLink,
  onExport,
}: ResultTableProps): ReactElement | null {
  const [scroller, setScroller] = useState<HTMLDivElement | null>(null);
  const [table, setTable] = useState<HTMLTableElement | null>(null);
  const [panelKey, setPanelKey] = useState<ColumnKey | null>(null);
  const filterButton = useRef<HTMLButtonElement>(null);
  const headerRow = useRef<HTMLTableRowElement>(null);
  const [fonts, setFonts] = useState<ColumnFonts | null>(null);
  const [paddings, setPaddings] = useState<number[]>([]);
  const columns = useMemo(() => columnsOf(task, scope), [task, scope]);
  const filterableColumns = useMemo(() => columns.filter((column) => column.isFilterable), [columns]);
  const scopedFilter = useMemo(() => filterOfScope(filter, scope), [filter, scope]);
  const statusLeadCount = columns.findIndex((column) => column.key === "class");

  const selectedIndex = useMemo(
    () => (selectedKey === null ? -1 : rows.findIndex((row) => row.key === selectedKey)),
    [rows, selectedKey],
  );
  const isSelectionListed = selectedIndex >= 0;
  const revealSelection = useEffectEvent((element: HTMLDivElement) => {
    const row = { top: HEADER_HEIGHT + selectedIndex * ROW_HEIGHT, height: ROW_HEIGHT };
    element.scrollTo({ top: scrollTopShowing(row, HEADER_HEIGHT, element) });
  });

  // Rows changing under an unchanged selection must not scroll the table back to it.
  useEffect(() => {
    if (isSelectionListed && scroller !== null) revealSelection(scroller);
  }, [selectedKey, isSelectionListed, scroller]);

  useLayoutEffect(() => {
    const row = headerRow.current;
    if (row === null) return;
    const headers = [...row.cells].slice(0, columns.length);
    const firstHeader = headers[0];
    const table = row.closest("table");
    if (firstHeader === undefined || table === null) return;
    setFonts({ cell: getComputedStyle(table).font, header: getComputedStyle(firstHeader).font });
    setPaddings(
      headers.map((header) => {
        const style = getComputedStyle(header);
        return parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
      }),
    );
  }, [isCollapsed, columns]);

  const widths = useMemo(
    () =>
      fonts === null
        ? columns.map((column) => column.maxWidth)
        : fittedColumnWidthsOf(columns, allRows, fonts, paddings, {
            sortedKey: order?.key ?? null,
            filteredKeys: new Set(columns.map((column) => column.key).filter((key) => filter[key] !== undefined)),
          }),
    [columns, allRows, fonts, paddings, order, filter],
  );

  const { first, last } = useVisibleRows(scroller, table, ROW_HEIGHT, rows.length, OVERSCAN);
  const visibleRows = rows.slice(first, last);
  const filteredCount = Object.keys(scopedFilter).length;
  const findingRows = useMemo(() => rows.filter((row) => row.kind === "finding"), [rows]);
  const keptCount = findingRows.filter((row) => row.finding.is_accepted).length;
  const totalFindingCount = useMemo(() => allRows.filter((row) => row.kind === "finding").length, [allRows]);
  const firstPanelKey =
    filterableColumns.find((column) => scopedFilter[column.key] !== undefined)?.key ??
    filterableColumns.find((column) => column.key === "class")?.key ??
    filterableColumns[0]?.key ??
    null;

  const setCondition = (key: ColumnKey, condition: ColumnCondition | undefined) => {
    const next = { ...filter };
    if (condition === undefined) delete next[key];
    else next[key] = condition;
    onFilterChange(next);
  };

  const cycleOrder = (key: ColumnKey) => {
    const isDescendingFirst = key === "confidence" || key === "area";
    if (order === null || order.key !== key) onOrderChange({ key, isDescending: isDescendingFirst });
    else if (order.isDescending === isDescendingFirst) onOrderChange({ key, isDescending: !order.isDescending });
    else onOrderChange(null);
  };

  const moveSelection = (delta: number) => {
    const next = rows[clamp(selectedIndex + delta, 0, rows.length - 1)];
    if (next !== undefined) onSelectRow(next);
  };

  const renderCell = (row: TableRow, column: ColumnDefinition): ReactNode => {
    const text = cellTextOf(row, column.key);
    switch (column.key) {
      case "keep":
        return row.kind === "finding" ? (
          <input
            type="checkbox"
            checked={row.finding.is_accepted}
            title="Checked findings are exported; uncheck to reject this one"
            onClick={(event) => event.stopPropagation()}
            onChange={(event) => onSetAccepted([row], event.target.checked)}
          />
        ) : null;
      case "media":
        return (
          <>
            {row.outdated !== null && <span className="outdated-mark">⚠</span>}
            {text}
          </>
        );
      case "frame":
      case "prompt":
      case "area":
      case "x1":
      case "y1":
      case "x2":
      case "y2":
        return text;
      case "class":
        if (row.kind === "status") return null;
        return (
          <>
            <span
              className="swatch inline-swatch"
              style={{ background: classColorOf(classColors, row.finding.class_name, SWATCH_FALLBACK_COLOR) }}
            />
            {text}
          </>
        );
      case "template": {
        const template = row.kind === "finding" ? row.finding.matched_template : null;
        if (template === null) return null;
        return template === PLAIN_TEMPLATE ? <span className="muted">None</span> : <TemplateText template={template} />;
      }
      case "confidence":
        if (row.kind === "status") return null;
        return (
          <>
            {text}
            {row.scores.length > 0 && (
              <ScoreBars
                scores={row.scores}
                colorOf={(className) => classColorOf(classColors, className, SWATCH_FALLBACK_COLOR)}
              />
            )}
          </>
        );
      default: {
        const unexpected: never = column.key;
        throw new TypeError(`Unexpected column: ${String(unexpected)}`);
      }
    }
  };

  return (
    <div className="result-table">
      <ResultsHeading
        title={title}
        icon={<MediaKindGlyph kind={scope === "images" ? "image" : "video"} />}
        isCollapsed={isCollapsed}
        onToggle={onToggleCollapsed}
      >
        {!isCollapsed && (
          <button
            ref={filterButton}
            className={`small filter-button${filteredCount > 0 ? " active" : ""}${panelKey === null ? "" : " open"}`}
            title="Filter the listed findings"
            onClick={() => setPanelKey(panelKey === null ? firstPanelKey : null)}
          >
            <FilterGlyph />
            Filter{filteredCount > 0 && ` · ${filteredCount}`}
          </button>
        )}
        <span className="muted small">
          {filteredCount > 0 ? `${findingRows.length} of ${totalFindingCount}` : findingRows.length} listed
        </span>
        <span className="grow" />
        {lastExportLink}
        {exportProgress ?? (
          <button
            className="export-button"
            disabled={exportDisabledReason !== null}
            onClick={onExport}
            title={exportDisabledReason ?? `Export the listed pictures with their kept findings (${shortcutText("E")})`}
          >
            <ExportGlyph />
            Export {exportCount}
          </button>
        )}
      </ResultsHeading>
      {!isCollapsed && (
        <div
          ref={setScroller}
          className="table-wrap"
          tabIndex={0}
          onKeyDown={(event) => {
            if (event.key === "ArrowDown") {
              event.preventDefault();
              moveSelection(1);
            } else if (event.key === "ArrowUp") {
              event.preventDefault();
              moveSelection(-1);
            } else if (event.key === " " && event.target === event.currentTarget) {
              // Space on a control inside the table, such as a checkbox or a sort header, belongs to that control.
              event.preventDefault();
              const row = rows[selectedIndex];
              if (row?.kind === "finding") onSetAccepted([row], !row.finding.is_accepted);
            }
          }}
        >
          <table ref={setTable} className="data-table">
            <colgroup>
              {columns.map((column, index) => (
                <col key={column.key} style={{ width: widths[index] }} />
              ))}
              <col />
            </colgroup>
            <thead>
              <tr ref={headerRow}>
                {columns.map((column) => (
                  <th
                    key={column.key}
                    title="Click to sort"
                    tabIndex={0}
                    aria-sort={order?.key !== column.key ? "none" : order.isDescending ? "descending" : "ascending"}
                    onClick={() => cycleOrder(column.key)}
                    onKeyDown={onPressKeys(() => cycleOrder(column.key))}
                  >
                    {column.key === "keep" ? (
                      <MixedCheckbox
                        checkedCount={keptCount}
                        totalCount={findingRows.length}
                        title="Keep every listed finding; uncheck to reject them all"
                        onChange={(isChecked) => onSetAccepted(findingRows, isChecked)}
                      />
                    ) : (
                      column.label
                    )}
                    {order?.key === column.key && (order.isDescending ? " ▾" : " ▴")}
                    {filter[column.key] !== undefined && (
                      <span
                        className="funnel"
                        role="button"
                        tabIndex={0}
                        aria-label={`Filter by ${column.label}`}
                        onKeyDown={onPressKeys(() => setPanelKey(column.key))}
                        onClick={(event) => {
                          event.stopPropagation();
                          setPanelKey(column.key);
                        }}
                      >
                        <FilterGlyph />
                      </span>
                    )}
                  </th>
                ))}
                <th className="filler" />
              </tr>
            </thead>
            <tbody>
              {rows.length === 0 && (
                <tr className="status">
                  <td colSpan={columns.length + 1}>{allRows.length > 0 ? "Nothing passes the filters." : emptyText}</td>
                </tr>
              )}
              {first > 0 && <SpacerRow rowCount={first} columnCount={columns.length + 1} />}
              {visibleRows.map((row) => {
                const isCurrent = pictureKeyOf(row.path, row.frame) === currentPictureKey;
                const isSelected = row.key === selectedKey;
                const classes = [
                  isSelected ? "selected" : isCurrent ? "current" : "",
                  row.kind === "status" ? "status" : row.finding.is_accepted ? "" : "rejected",
                  row.kind === "finding" && !row.finding.is_passing ? "below-minimum" : "",
                ].join(" ");
                return (
                  <tr key={row.key} className={classes} onClick={() => onSelectRow(row)} style={{ height: ROW_HEIGHT }}>
                    {row.kind === "status" ? (
                      <>
                        {columns.slice(0, statusLeadCount).map((column) => (
                          <td key={column.key} title={column.key === "media" ? row.path : undefined}>
                            {renderCell(row, column)}
                          </td>
                        ))}
                        <td colSpan={columns.length - statusLeadCount + 1}>{row.text}</td>
                      </>
                    ) : (
                      <>
                        {columns.map((column) => (
                          <td
                            key={column.key}
                            className={`${column.isNumeric ? "number" : ""}${column.key === "keep" ? "" : " strike"}`}
                            title={
                              column.key === "media"
                                ? row.outdated === null
                                  ? row.path
                                  : `${row.path}\nInferred with other classes: ${row.outdated}`
                                : undefined
                            }
                          >
                            {renderCell(row, column)}
                          </td>
                        ))}
                        <td className="filler" />
                      </>
                    )}
                  </tr>
                );
              })}
              {last < rows.length && <SpacerRow rowCount={rows.length - last} columnCount={columns.length + 1} />}
            </tbody>
          </table>
        </div>
      )}
      {panelKey !== null && !isCollapsed && (
        <FilterPanel
          columns={filterableColumns}
          rows={allRows}
          filter={scopedFilter}
          initialKey={panelKey}
          anchor={filterButton}
          listedCount={findingRows.length}
          totalCount={totalFindingCount}
          classColors={classColors}
          onConditionChange={setCondition}
          onClear={() => onFilterChange({})}
          onClose={() => setPanelKey(null)}
        />
      )}
    </div>
  );
}
