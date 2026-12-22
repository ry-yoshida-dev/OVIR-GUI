import { type ReactNode, useState } from "react";
import { api, errorMessage } from "@/api/client";
import type { Profile, StatisticsPayload, Thresholds } from "@/api/types";
import { useAsyncResource } from "@/behaviors/useAsyncResource";
import { useStoredState } from "@/behaviors/useStoredState";
import type { ClassColors } from "@/domain/frameView";
import { type FieldGuards, oneOf } from "@/domain/guards";
import { countedNoun, formatCount } from "@/domain/statisticsFormat";
import { DEFAULT_TASK, taskViewOf } from "@/domain/taskViews";
import { Dialog } from "@/components/Dialog";
import { RenderErrorBoundary } from "@/components/RenderErrorBoundary";
import { WarningStrip } from "@/components/WarningStrip";
import { ComparisonView } from "./ComparisonView";
import { OverviewView } from "./OverviewView";
import { PicturesView } from "./PicturesView";
import { RelationsView } from "./RelationsView";
import { ThresholdView } from "./ThresholdView";
import "./Statistics.css";

type StatisticsView = "overview" | "thresholds" | "relations" | "pictures" | "comparison";

interface StatisticsLayout {
  readonly view: StatisticsView;
}

interface StatisticsNavEntry {
  readonly view: StatisticsView;
  readonly label: string;
  readonly descriptionOf: (payload: StatisticsPayload) => string;
}

interface StatisticsDialogProps {
  readonly refreshToken: string;
  readonly thresholds: Thresholds;
  readonly classColors: ClassColors;
  readonly profiles: readonly Profile[];
  readonly shownKey: string | null;
  readonly comparedKey: string | null;
  readonly onThresholdsChange: (thresholds: Thresholds) => void;
  readonly onCompare: (key: string | null) => void;
  readonly onInferAll: () => void;
  readonly onOpenPicture: (path: string, frame: number | null) => void;
  readonly onClose: () => void;
}

const STATISTICS_DEBOUNCE_MILLISECONDS = 150;
const DEFAULT_LAYOUT: StatisticsLayout = { view: "overview" };
const LAYOUT_FIELDS: FieldGuards<StatisticsLayout> = {
  view: oneOf("overview", "thresholds", "relations", "pictures", "comparison"),
};

const NAV_ENTRIES: StatisticsNavEntry[] = [
  {
    view: "overview",
    label: "Overview",
    descriptionOf: (payload) =>
      payload.statistics === null ? "Classes at a glance" : countedNoun(payload.statistics.classes.length, "class", "classes"),
  },
  {
    view: "thresholds",
    label: "Thresholds",
    descriptionOf: () => "What each minimum keeps",
  },
  {
    view: "relations",
    label: "Relations",
    descriptionOf: (payload) =>
      payload.task === "classification" ? "Runner-ups and gaps" : "Overlaps and co-occurrence",
  },
  {
    view: "pictures",
    label: "Pictures",
    descriptionOf: () => "Pictures worth a look",
  },
  {
    view: "comparison",
    label: "Comparison",
    descriptionOf: (payload) => (payload.compared_model === null ? "Against another model" : `vs ${payload.compared_model}`),
  },
];

/**
 * Statistics of the shown results in one window: an overview of every class, the threshold curves, how classes
 * relate, pictures worth a look and the comparison with another model.
 */
export function StatisticsDialog({
  refreshToken,
  thresholds,
  classColors,
  profiles,
  shownKey,
  comparedKey,
  onThresholdsChange,
  onCompare,
  onInferAll,
  onOpenPicture,
  onClose,
}: StatisticsDialogProps): ReactNode {
  const [error, setError] = useState("");
  const [layout, setLayout] = useStoredState<StatisticsLayout>(
    "ovir-gui.statistics",
    DEFAULT_LAYOUT,
    LAYOUT_FIELDS,
  );
  const [focusedClass, setFocusedClass] = useState<string | null>(null);
  const [loadAttempt, setLoadAttempt] = useState(0);
  const payload = useAsyncResource(`${refreshToken}:${loadAttempt}`, api.statistics, {
    debounceMilliseconds: STATISTICS_DEBOUNCE_MILLISECONDS,
    onLoaded: () => setError(""),
    onError: (caught) => setError(errorMessage(caught)),
  });
  const taskView = taskViewOf(payload?.task ?? DEFAULT_TASK);
  const isClassification = payload?.task === "classification";
  const statistics = payload?.statistics ?? null;
  const pendingCount =
    statistics === null || statistics.recognized_count === 0 ? 0 : statistics.picture_count - statistics.recognized_count;
  const openPicture = (path: string, frame: number | null) => {
    onOpenPicture(path, frame);
    onClose();
  };
  const select = (view: StatisticsView) => {
    if (view !== "thresholds") setFocusedClass(null);
    setLayout({ view });
  };

  const content = (() => {
    if (payload === null && error !== "")
      return (
        <div className="statistics-placeholder">
          <strong>The statistics could not be loaded</strong>
          <button type="button" onClick={() => setLoadAttempt((attempt) => attempt + 1)}>
            Retry
          </button>
        </div>
      );
    if (payload === null) return <div className="statistics-placeholder">Loading statistics…</div>;
    if (layout.view === "comparison")
      return (
        <ComparisonView
          comparison={payload.comparison}
          isClassification={isClassification}
          shownModel={payload.model}
          comparedModel={payload.compared_model}
          profiles={profiles}
          shownKey={shownKey}
          comparedKey={comparedKey}
          classColors={classColors}
          onCompare={onCompare}
          onOpenPicture={openPicture}
        />
      );
    if (statistics === null || statistics.recognized_count === 0)
      return (
        <div className="statistics-placeholder">
          <strong>No results yet</strong>
          <span>Recognize pictures with a model; their {taskView.findingNoun} are analysed here as they arrive.</span>
        </div>
      );
    switch (layout.view) {
      case "overview":
        return (
          <OverviewView
            statistics={statistics}
            isClassification={isClassification}
            thresholds={thresholds}
            classColors={classColors}
            onFocusClass={(className) => {
              setFocusedClass(className);
              setLayout({ view: "thresholds" });
            }}
          />
        );
      case "thresholds":
        return (
          <ThresholdView
            statistics={statistics}
            isClassification={isClassification}
            thresholds={thresholds}
            classColors={classColors}
            focusedClass={focusedClass}
            onThresholdsChange={onThresholdsChange}
          />
        );
      case "relations":
        return <RelationsView statistics={statistics} classColors={classColors} />;
      case "pictures":
        return (
          <PicturesView
            statistics={statistics}
            isClassification={isClassification}
            classColors={classColors}
            onOpenPicture={openPicture}
          />
        );
      default: {
        const unknown: never = layout.view;
        throw new TypeError(`Unknown statistics view: ${String(unknown)}`);
      }
    }
  })();

  return (
    <Dialog
      className="statistics-dialog"
      width="min(1240px, calc(100vw - 48px))"
      height="calc(100vh - 64px)"
      onClose={onClose}
      title={
        <span className="statistics-title">
          <span>Statistics</span>
          {payload !== null && (
            <span className="statistics-scope">
              <span className="statistics-scope-task">{taskView.label}</span>
              <span className="statistics-scope-model">{payload.model ?? "No results shown"}</span>
              {statistics !== null && pendingCount === 0 && (
                <span className="statistics-scope-count">
                  {formatCount(statistics.recognized_count)} of {countedNoun(statistics.picture_count, "picture")}{" "}
                  recognized
                </span>
              )}
            </span>
          )}
        </span>
      }
    >
      <nav className="statistics-nav" aria-label="Statistics views">
        {NAV_ENTRIES.map((entry) => (
          <button
            key={entry.view}
            className={`statistics-nav-entry${entry.view === layout.view ? " active" : ""}`}
            aria-current={entry.view === layout.view ? "page" : undefined}
            onClick={() => select(entry.view)}
          >
            <span className="statistics-nav-label">{entry.label}</span>
            {payload !== null && <span className="statistics-nav-description">{entry.descriptionOf(payload)}</span>}
          </button>
        ))}
      </nav>
      <div className="statistics-content">
        {error !== "" && <div className="error-text">{error}</div>}
        {statistics !== null && pendingCount > 0 && (
          <div className="statistics-warning">
            <WarningStrip
              action={
                payload?.is_pending_inferable === true && (
                  <button className="small" onClick={onInferAll}>
                    Infer All
                  </button>
                )
              }
            >
              {formatCount(pendingCount)} of {countedNoun(statistics.picture_count, "picture")}{" "}
              {pendingCount === 1 ? "is" : "are"} not inferred yet and {pendingCount === 1 ? "is" : "are"} left out of
              these statistics.
              {payload?.is_pending_inferable !== true && " Choose the model settings of these results to infer them."}
            </WarningStrip>
          </div>
        )}
        <RenderErrorBoundary key={layout.view} subject="This view">
          {content}
        </RenderErrorBoundary>
      </div>
    </Dialog>
  );
}
