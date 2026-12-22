import type { ReactNode } from "react";
import type { ResultStatisticsPayload, Thresholds } from "@/api/types";
import type { ClassColors } from "@/domain/frameView";
import { countedNoun, formatCount, formatShare, shareOf } from "@/domain/statisticsFormat";
import { ChartLegend } from "./ChartLegend";
import { ClassTable } from "./ClassTable";
import { ColumnChart } from "./ColumnChart";
import { ShareBar } from "./ShareBar";
import { StatisticsCard } from "./StatisticsCard";
import { StatTile } from "./StatTile";
import { REVIEW_COLORS } from "./statisticsColors";

interface OverviewViewProps {
  readonly statistics: ResultStatisticsPayload;
  readonly isClassification: boolean;
  readonly thresholds: Thresholds;
  readonly classColors: ClassColors;
  readonly onFocusClass: (className: string) => void;
}

/**
 * Headline figures of the shown results, one row per class and how many findings the pictures keep.
 */
export function OverviewView({
  statistics,
  isClassification,
  thresholds,
  classColors,
  onFocusClass,
}: OverviewViewProps): ReactNode {
  const recognized = statistics.recognized_count;
  const keptPictureCount = recognized - statistics.empty_picture_count;
  const distribution = statistics.kept_count_distribution;
  const lastBucket = distribution.length - 1;
  const reviewSegments = [
    { key: "kept", label: "Kept", value: statistics.kept_count, color: REVIEW_COLORS.kept },
    { key: "below", label: "Filtered out", value: statistics.below_minimum_count, color: REVIEW_COLORS.below },
    { key: "rejected", label: "Rejected", value: statistics.rejected_count, color: REVIEW_COLORS.rejected },
  ];
  const legend = reviewSegments.map((segment) => ({ key: segment.key, label: segment.label, color: segment.color }));

  return (
    <div className="statistics-view">
      <div className="stat-tiles">
        <StatTile
          label={isClassification ? "Labelled pictures" : "Kept findings"}
          value={formatCount(statistics.kept_count)}
          detail={`of ${formatCount(statistics.finding_count)} ${isClassification ? "classified" : "stored"} · ${formatShare(shareOf(statistics.kept_count, statistics.finding_count))}`}
          hint="Kept, filtered out by the minimum or the duplicate suppression, and rejected by you"
        >
          <ShareBar total={statistics.finding_count} segments={reviewSegments} />
        </StatTile>
        {!isClassification && (
          <StatTile
            label="Pictures with findings"
            value={formatCount(keptPictureCount)}
            detail={
              statistics.empty_picture_count === 0
                ? "every recognized picture keeps one"
                : `${countedNoun(statistics.empty_picture_count, "picture")} keep nothing`
            }
          />
        )}
      </div>
      <StatisticsCard
        title="Classes"
        description="Select a class to tune its minimum confidence."
        aside={<ChartLegend entries={legend} />}
      >
        <ClassTable
          classes={statistics.classes}
          recognizedCount={recognized}
          isClassification={isClassification}
          thresholds={thresholds}
          classColors={classColors}
          onFocusClass={onFocusClass}
        />
      </StatisticsCard>
      {!isClassification && (
        <StatisticsCard
          title="Findings per picture"
          description={`How many findings the ${formatCount(statistics.recognized_count)} recognized pictures keep.`}
        >
          <ColumnChart
            color="var(--stat-meter)"
            height={130}
            isValueShown
            axisLabel="Kept findings on one picture"
            columns={distribution.map((count, bucket) => ({
              key: String(bucket),
              label: bucket === lastBucket ? `${bucket}+` : String(bucket),
              value: count,
              title: `${countedNoun(count, "picture")} keep ${bucket === lastBucket ? `${bucket} or more` : bucket} ${bucket === 1 ? "finding" : "findings"}`,
              isMuted: bucket === 0,
            }))}
          />
        </StatisticsCard>
      )}
    </div>
  );
}
