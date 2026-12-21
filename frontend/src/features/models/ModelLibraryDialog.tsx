import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/api/client";
import type {
  ModelBenchmark,
  ModelState,
  PresetEntry,
  StoredWeights,
} from "@/api/types";
import { onPressKeys } from "@/behaviors/pressKeys";
import type { Call } from "@/behaviors/useActionRunner";
import { formattedByteSize } from "@/domain/numbers";
import { promptInputKindsOf, promptInputsAcross } from "@/domain/promptInputs";
import { Dialog } from "@/components/Dialog";
import { useDialogs } from "@/components/DialogHost";
import { TrashGlyph } from "@/components/glyphs/TrashGlyph";
import { type BenchmarkPoint, ModelBenchmarkChart } from "./ModelBenchmarkChart";

type SortKey = "catalog" | "lvis_ap" | "gflops";

interface ModelRow {
  readonly key: string;
  readonly family: string;
  readonly preset: PresetEntry;
  readonly catalogIndex: number;
}

interface SortOrder {
  readonly key: SortKey;
  readonly isAscending: boolean;
}

interface ModelLibraryDialogProps {
  readonly model: ModelState;
  readonly call: Call;
  readonly onSelectPreset: (family: string, presetName: string) => void;
  readonly onClose: () => void;
}

const VALIDATION_MARK = "*";
const TRAINED_ON_LVIS_MARK = "†";

function sortValueOf(row: ModelRow, key: SortKey): number | null {
  switch (key) {
    case "catalog":
      return null;
    case "lvis_ap":
      return row.preset.benchmark?.lvis_ap ?? null;
    case "gflops":
      return row.preset.benchmark?.gflops ?? null;
    default: {
      const unknown: never = key;
      throw new TypeError(`Unknown sort key: ${String(unknown)}`);
    }
  }
}

function sortedRows(rows: readonly ModelRow[], order: SortOrder): ModelRow[] {
  return rows.toSorted((left, right) => {
    const leftValue = sortValueOf(left, order.key);
    const rightValue = sortValueOf(right, order.key);
    if (leftValue !== null && rightValue !== null && leftValue !== rightValue)
      return order.isAscending
        ? leftValue - rightValue
        : rightValue - leftValue;
    if (leftValue !== null && rightValue === null) return -1;
    if (leftValue === null && rightValue !== null) return 1;
    return left.catalogIndex - right.catalogIndex;
  });
}

function formattedAccuracy(benchmark: ModelBenchmark | null): string {
  if (benchmark?.lvis_ap == null) return "—";
  return (
    benchmark.lvis_ap.toFixed(1) +
    (benchmark.lvis_split === "val" ? VALIDATION_MARK : "") +
    (benchmark.is_lvis_zero_shot ? "" : TRAINED_ON_LVIS_MARK)
  );
}

/**
 * Every model of the current task in one table, each once with everything it can be used for, sortable by accuracy and
 * compute; clicking a row selects it. Downloaded weights show their size and can be
 * deleted from this computer, except those the chosen model loads.
 */
export function ModelLibraryDialog({
  model,
  call,
  onSelectPreset,
  onClose,
}: ModelLibraryDialogProps): ReactNode {
  const dialogs = useDialogs();
  const [storedWeights, setStoredWeights] = useState<ReadonlyMap<
    string,
    StoredWeights
  > | null>(null);
  const loadStoredWeights = useCallback(
    () =>
      call(async () => {
        const payload = await api.storedWeights();
        setStoredWeights(
          new Map(payload.stored.map((stored) => [stored.weights_path, stored])),
        );
      }),
    [call],
  );
  useEffect(() => {
    void loadStoredWeights();
  }, [loadStoredWeights]);
  const [order, setOrder] = useState<SortOrder>({
    key: "catalog",
    isAscending: true,
  });
  const rows: ModelRow[] = model.families
    .flatMap((family) =>
      family.presets.map((preset) => ({
        key: `${family.value}/${preset.name}`,
        family: family.value,
        preset,
      })),
    )
    .map((row, catalogIndex) => ({ ...row, catalogIndex }));
  const inputs = promptInputsAcross(rows.map((row) => row.preset));
  const isBenchmarked = rows.some((row) => row.preset.benchmark !== null);
  const headerRowSpan = inputs.length > 0 ? 2 : 1;
  const currentKey = `${model.family}/${model.selection.preset_name}`;
  const [hoveredKey, setHoveredKey] = useState<string | null>(null);
  const tableWrap = useRef<HTMLDivElement>(null);
  const plottedRows = rows.filter(
    (row) =>
      row.preset.benchmark?.lvis_ap != null &&
      row.preset.benchmark.gflops != null,
  );
  const families = [...new Set(plottedRows.map((row) => row.family))];
  const points: BenchmarkPoint[] = plottedRows.map((row) => ({
    key: row.key,
    family: row.family,
    familySlot: families.indexOf(row.family),
    presetName: row.preset.name,
    lvisAp: row.preset.benchmark?.lvis_ap ?? 0,
    gflops: row.preset.benchmark?.gflops ?? 0,
  }));

  const choose = (row: ModelRow) => {
    onClose();
    if (row.key !== currentKey) onSelectPreset(row.family, row.preset.name);
  };
  const hoverFromChart = (key: string | null) => {
    setHoveredKey(key);
    if (key === null) return;
    tableWrap.current
      ?.querySelector(`tr[data-key="${CSS.escape(key)}"]`)
      ?.scrollIntoView({ block: "nearest" });
  };

  const deleteWeights = async (stored: StoredWeights) => {
    const sharingCount =
      rows.filter((row) => row.preset.weights_path === stored.weights_path)
        .length - 1;
    const isConfirmed = await dialogs.confirm({
      title: "Delete Model Weights",
      message:
        `Delete ${stored.weights_path} (${formattedByteSize(stored.size_bytes)}) from this computer? ` +
        "Its results are kept, and it is downloaded again when you choose it." +
        (sharingCount > 0
          ? `\n${sharingCount} other ${sharingCount === 1 ? "model" : "models"} in this list use the same weights.`
          : ""),
      confirmLabel: "Delete",
      isDanger: true,
    });
    if (!isConfirmed) return;
    await call(() => api.deleteWeights(stored.weights_path));
    await loadStoredWeights();
  };
  const diskCell = (row: ModelRow) => {
    if (storedWeights === null) return <td />;
    const stored = storedWeights.get(row.preset.weights_path);
    if (stored === undefined) return <td className="number muted">—</td>;
    return (
      <td>
        <div
          className="model-library-disk"
          title={
            stored.is_in_use
              ? "Used by the chosen model; choose another model to delete it"
              : undefined
          }
        >
          <span className="small muted">
            {formattedByteSize(stored.size_bytes)}
          </span>
          <button
            className="section-action is-danger"
            disabled={stored.is_in_use}
            title={
              stored.is_in_use
                ? undefined
                : "Delete the downloaded weights from this computer"
            }
            aria-label={`Delete ${stored.weights_path}`}
            onClick={(event) => {
              event.stopPropagation();
              void deleteWeights(stored);
            }}
          >
            <TrashGlyph />
          </button>
        </div>
      </td>
    );
  };

  const sortBy = (key: SortKey) =>
    setOrder((current) =>
      current.key === key && key !== "catalog"
        ? { key, isAscending: !current.isAscending }
        : { key, isAscending: key !== "lvis_ap" },
    );
  const sortHeader = (key: SortKey, label: string, className?: string) => (
    <th
      className={className}
      rowSpan={headerRowSpan}
      title={
        key === "catalog"
          ? "Click to return to the catalog order"
          : "Click to sort; click again to reverse"
      }
      aria-sort={
        order.key !== key || key === "catalog"
          ? "none"
          : order.isAscending
            ? "ascending"
            : "descending"
      }
      tabIndex={0}
      onClick={() => sortBy(key)}
      onKeyDown={onPressKeys(() => sortBy(key))}
    >
      {label}
      {order.key === key &&
        key !== "catalog" &&
        (order.isAscending ? " ▴" : " ▾")}
    </th>
  );

  return (
    <Dialog
      title="Models"
      onClose={onClose}
      width={isBenchmarked ? 1060 : 900}
      height={isBenchmarked && points.length > 0 ? 860 : 620}
    >
      {points.length > 0 && (
        <ModelBenchmarkChart
          points={points}
          families={families}
          currentKey={currentKey}
          hoveredKey={hoveredKey}
          onHover={hoverFromChart}
          onChoose={(key) => {
            const row = rows.find((candidate) => candidate.key === key);
            if (row !== undefined) choose(row);
          }}
        />
      )}
      <div ref={tableWrap} className="table-wrap model-library-table">
        <table className="data-table">
          <colgroup>
            <col className="model-column" />
            {inputs.map((input) => (
              <col key={input.kind} className="prompt-input-column" />
            ))}
            {isBenchmarked && <col className="benchmark-column" />}
            {isBenchmarked && <col className="benchmark-column" />}
            <col className="weights-column" />
            <col className="on-disk-column" />
          </colgroup>
          <thead>
            <tr>
              {sortHeader("catalog", "Model")}
              {inputs.length > 0 && (
                <th
                  className="static-header input-group-header"
                  colSpan={inputs.length}
                >
                  Supported prompts
                </th>
              )}
              {isBenchmarked && sortHeader("lvis_ap", "LVIS AP", "number")}
              {isBenchmarked && sortHeader("gflops", "GFLOPs", "number")}
              <th className="static-header" rowSpan={headerRowSpan}>
                Weights
              </th>
              <th
                className="static-header number"
                rowSpan={headerRowSpan}
                title="Disk space of the downloaded weights on this computer"
              >
                On disk
              </th>
            </tr>
            {inputs.length > 0 && (
              <tr>
                {inputs.map((input) => (
                  <th
                    key={input.kind}
                    className="static-header input-header"
                    title={input.hint}
                  >
                    {input.label}
                  </th>
                ))}
              </tr>
            )}
          </thead>
          <tbody>
            {sortedRows(rows, order).map((row) => {
              const isCurrent = row.key === currentKey;
              const classNames = [
                isCurrent ? "current" : "",
                row.key === hoveredKey ? "is-hovered" : "",
              ].filter((name) => name !== "");
              return (
                <tr
                  key={row.key}
                  data-key={row.key}
                  className={classNames.join(" ") || undefined}
                  aria-current={isCurrent}
                  tabIndex={0}
                  onFocus={() => setHoveredKey(row.key)}
                  onBlur={() => setHoveredKey(null)}
                  onKeyDown={onPressKeys(() => choose(row))}
                  onMouseEnter={() => setHoveredKey(row.key)}
                  onMouseLeave={() => setHoveredKey(null)}
                  onClick={() => choose(row)}
                >
                  <td className="model-library-name">
                    <div className="small muted">{row.family}</div>
                    <div className={isCurrent ? "is-current-preset" : undefined}>
                      {row.preset.name}
                      {row.preset.licenses.length > 0 && (
                        <span
                          className="badge warning"
                          title={`Needs ${row.preset.licenses.join(", ")}`}
                        >
                          {row.preset.licenses.join(", ")}
                        </span>
                      )}
                    </div>
                  </td>
                  {inputs.map((input, inputIndex) => {
                    const isAccepted = promptInputKindsOf(row.preset).has(
                      input.kind,
                    );
                    return (
                      <td
                        key={input.kind}
                        className={
                          inputIndex === inputs.length - 1
                            ? "input-check is-group-end"
                            : "input-check"
                        }
                        aria-label={isAccepted ? input.label : undefined}
                      >
                        {isAccepted ? "✓" : ""}
                      </td>
                    );
                  })}
                  {isBenchmarked && (
                    <td className="number">
                      {formattedAccuracy(row.preset.benchmark)}
                    </td>
                  )}
                  {isBenchmarked && (
                    <td className="number">
                      {row.preset.benchmark?.gflops?.toFixed(0) ?? "—"}
                    </td>
                  )}
                  <td className="mono small muted" title={row.preset.weights_path}>
                    {row.preset.weights_path}
                  </td>
                  {diskCell(row)}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {isBenchmarked && (
        <div className="small muted model-library-notes">
          <div>
            <b>LVIS AP</b> Zero-shot box AP on LVIS minival from the paper or
            model card of the checkpoint; — when not reported.{" "}
            {VALIDATION_MARK} LVIS v1.0 val, which scores lower than minival.{" "}
            {TRAINED_ON_LVIS_MARK} LVIS was used in training, so not zero-shot.
          </div>
          <div>
            <b>GFLOPs</b> Theoretical compute of one detection of{" "}
            {model.benchmark_phrase_count} prompts on the Hugging Face model;
            fewer is faster. Florence-2 writes its boxes as text, so each further
            box adds decoding.
          </div>
        </div>
      )}
    </Dialog>
  );
}
