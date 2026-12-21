import { useCallback, useMemo } from "react";
import { api } from "@/api/client";
import type {
  DuplicateSuppression,
  Thresholds,
  WorkspaceState,
} from "@/api/types";
import { ReviewFilter } from "@/domain/reviewFilter";
import type { Call } from "@/behaviors/useActionRunner";
import { type DraftValue, useDraftValue } from "@/behaviors/useDraftValue";

export interface ReviewDraft {
  readonly thresholds: DraftValue<Thresholds>;
  readonly suppression: DraftValue<DuplicateSuppression>;
  readonly reviewFilter: ReviewFilter | null;
  readonly draftFilter: ReviewFilter | null;
  /** Sends the changes still waiting, so that they reach the task they were made for before it is switched. */
  readonly flush: () => Promise<void>;
}

const COMMIT_DELAY_MILLISECONDS = 120;

/**
 * Holds the review thresholds being dragged before the server confirms them, with the filter that previews them.
 */
export function useReviewDraft(
  state: WorkspaceState | null,
  call: Call,
): ReviewDraft {
  const commitThresholds = useCallback(
    (thresholds: Thresholds) => call(() => api.setThresholds(thresholds)),
    [call],
  );
  const commitSuppression = useCallback(
    (suppression: DuplicateSuppression) =>
      call(() => api.setSuppression(suppression)),
    [call],
  );
  const scope = state?.task.value ?? "";
  const thresholds = useDraftValue(state?.thresholds ?? null, {
    scope,
    delayMilliseconds: COMMIT_DELAY_MILLISECONDS,
    onCommit: commitThresholds,
  });
  const suppression = useDraftValue(state?.suppression ?? null, {
    scope,
    delayMilliseconds: COMMIT_DELAY_MILLISECONDS,
    onCommit: commitSuppression,
  });
  const flushThresholds = thresholds.flush;
  const flushSuppression = suppression.flush;
  const flush = useCallback(async () => {
    await Promise.all([flushThresholds(), flushSuppression()]);
  }, [flushThresholds, flushSuppression]);
  const reviewFilter = useMemo(
    () =>
      thresholds.value === null || suppression.value === null
        ? null
        : new ReviewFilter(thresholds.value, suppression.value),
    [thresholds.value, suppression.value],
  );
  const draftFilter =
    thresholds.isDraft || suppression.isDraft ? reviewFilter : null;
  return { thresholds, suppression, reviewFilter, draftFilter, flush };
}
